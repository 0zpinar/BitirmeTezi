"""Benchmark Veri Seti Kayıt Defteri, İndirme, Yerel Doğrulama ve Standart Şemaya Dönüştürme Aracı (M01).

Sorumlu: Ahmed Taha Özpınar
Kullanım Örnekleri:
    # Veri seti kayıt defterini listele:
    .venv\\Scripts\\python.exe scripts/prepare_datasets.py --list

    # OneDrive'ı şişirmeden hafif örnek standart şema + 4 veri grubu için %60/%20/%20 split üret:
    .venv\\Scripts\\python.exe scripts/prepare_datasets.py --generate-sample --out-dir data

    # Gerçek veri setini OneDrive dışı klasöre indir ve standart şemaya dönüştür:
    .venv\\Scripts\\python.exe scripts/prepare_datasets.py --download komatsuna --raw-dir C:/Datasets/raw
    .venv\\Scripts\\python.exe scripts/prepare_datasets.py --convert komatsuna --input-dir C:/Datasets/raw/komatsuna --out-dir C:/Datasets/processed

    # Standart şemaya dönüştürülmüş dizinlerin zaman aralığı, etiket ve UNL-CPPD yan görünüm bütünlüğünü doğrula:
    .venv\\Scripts\\python.exe scripts/prepare_datasets.py --verify data/processed/sample_aberystwyth --expected-dt 0.25
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime
import http.client
import io
import json
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.request
import zipfile

import cv2
import numpy as np

# src/ dizinini modül yoluna ekle
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from common.contracts import Modality  # noqa: E402
from common.errors import CorruptInputError  # noqa: E402
from m01.drought_pipeline import (  # noqa: E402
    align_sideview_top_shelf_subpixel,
    embed_variable_crops_on_fixed_canvas,
    segment_ngb_maize_roi,
)
from m01.schema import (  # noqa: E402
    PlantSequenceLoader,
    parse_timestamp_to_hours,
    safe_imread,
    write_standard_plant_sequence,
)
from m01.splitter import create_plant_id_split, save_split_manifest  # noqa: E402
from m01.tray_cropper import TrayGridSpec, crop_tray_to_pots  # noqa: E402


@dataclass(frozen=True, slots=True)
class BenchmarkDatasetSpec:
    """Rapor Bölüm 2.1'de tanımlanan açık erişimli benchmark veri setleri."""

    key: str
    title: str
    doi_or_portal: str
    direct_archive_url: str | None
    approx_size_gb: float
    sampling_period_hours: float
    modality: Modality
    notes: str


DATASET_REGISTRY: dict[str, BenchmarkDatasetSpec] = {
    "aberystwyth": BenchmarkDatasetSpec(
        key="aberystwyth",
        title="Aberystwyth Leaf Evaluation Dataset (Aberystwyth Univ., UK)",
        doi_or_portal="https://doi.org/10.5281/zenodo.168158",
        direct_archive_url="https://zenodo.org/api/records/168158/files-archive",
        approx_size_gb=3.6,
        sampling_period_hours=0.25,
        modality="RGB",
        notes="20 saksı/tepsi 2592x1944 PNG; M01'de ~380x380 px ROI kırpılır, gece boşlukları korunur ve ECC ile hizalanır.",
    ),
    "komatsuna": BenchmarkDatasetSpec(
        key="komatsuna",
        title="KOMATSUNA RGB-D Dataset (Kyushu Univ. LIMU Lab)",
        doi_or_portal="https://limu.ait.kyushu-u.ac.jp/~agri/komatsuna/",
        direct_archive_url="https://limu.ait.kyushu-u.ac.jp/~agri/komatsuna/rgbd_plant.zip",
        approx_size_gb=1.5,
        sampling_period_hours=4.0,
        modality="RGB-D",
        notes="5 bitki x 60 zaman adımı (4 sa aralık), 640x480 RGB + 16-bit Depth (mm) + renkli GT maske.",
    ),
    "oppd_unl": BenchmarkDatasetSpec(
        key="oppd_unl",
        title="OPPD Kuraklık Time-Lapse & UNL-CPPD Dataset B (Yan Görünüm)",
        doi_or_portal="https://doi.org/10.3390/rs12081246 | https://zenodo.org/records/7501825 | https://plantvision.unl.edu/dataset",
        direct_archive_url="https://zenodo.org/api/records/7501825/files/seedlings.zip/content",
        approx_size_gb=2.4,
        sampling_period_hours=24.0,
        modality="RGB",
        notes="OPPD gerçek G1 (Ideal) vs G2 (Drought) track_id zaman serileri Zenodo HTTP-Range ile indirilir; UNL-CPPD için 0°/90° yan görünüm yerel doğrulaması yapılır.",
    ),
    "chronoroot_cvppp": BenchmarkDatasetSpec(
        key="chronoroot_cvppp",
        title="ChronoRoot 2.0 & CVPPP LSC Benchmark",
        doi_or_portal="https://doi.org/10.5524/102804 | https://huggingface.co/datasets/ngaggion/ChronoRoot2",
        direct_archive_url="https://huggingface.co/datasets/ngaggion/ChronoRoot2/resolve/main/README.md",
        approx_size_gb=1.8,
        sampling_period_hours=0.25,
        modality="NIR",
        notes="HuggingFace/GigaDB üzerinden indirilen 15 dk NIR sirkadiyen büyüme videoları ve CVPPP A1-A4 rozet maskeleri.",
    ),
    "maize_sideview": BenchmarkDatasetSpec(
        key="maize_sideview",
        title="NC State Maize Drought Stress Side-View Time-Lapse (Zenodo 10991581 — R04/UNL-CPPD Gerçek Yan-Görünüm Karşılığı)",
        doi_or_portal="https://doi.org/10.5281/zenodo.10991581 | https://zenodo.org/records/10991581",
        direct_archive_url="https://zenodo.org/api/records/10991581/files/Trial001_1.zip/content",
        approx_size_gb=17.0,
        sampling_period_hours=24.0,
        modality="RGB",
        notes=(
            "plantvision.unl.edu/dataset portalının HTTP 404 döndürmesi nedeniyle Rapor Bölüm 2.1 Grup 3 açık arşiv "
            "stratejisi uyarınca gerçek çok-günlü mısır kuraklık yan-görünüm serisi olarak Zenodo 10991581 "
            "(Trial001, 4 mısır x 10 gün, 2020-10-14..2020-10-23, NGB yan kamera) HTTP-Range ile standart M01 şemasına aktarılır."
        ),
    ),
}


class _HTTPRangeStream(io.RawIOBase):
    """Uzak ZIP arşivlerinin tamamını indirmeden HTTP 206 Partial Content ile seçili girdileri okur."""

    def __init__(self, url: str) -> None:
        self.url = url
        req = urllib.request.Request(url, headers={"Range": "bytes=0-0", "User-Agent": "plant-kinematics-4d/0.1"})
        with urllib.request.urlopen(req, timeout=30) as r:
            self.size = int(r.headers["Content-Range"].split("/")[-1])
        self.pos = 0

    def seekable(self) -> bool:
        return True

    def readable(self) -> bool:
        return True

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        if whence == io.SEEK_SET:
            self.pos = offset
        elif whence == io.SEEK_CUR:
            self.pos += offset
        elif whence == io.SEEK_END:
            self.pos = self.size + offset
        return self.pos

    def tell(self) -> int:
        return self.pos

    def readinto(self, b: bytearray | memoryview) -> int:  # type: ignore[override]
        if self.pos >= self.size:
            return 0
        end = min(self.pos + len(b) - 1, self.size - 1)
        last_err: Exception | None = None
        for attempt in range(4):
            try:
                req = urllib.request.Request(
                    self.url,
                    headers={"Range": f"bytes={self.pos}-{end}", "User-Agent": "plant-kinematics-4d/0.1"},
                )
                with urllib.request.urlopen(req, timeout=45) as r:
                    data = r.read()
                n = len(data)
                b[:n] = data
                self.pos += n
                return n
            except http.client.IncompleteRead as inc:
                if inc.partial:
                    n = len(inc.partial)
                    b[:n] = inc.partial
                    self.pos += n
                    return n
                last_err = inc
            except (urllib.error.URLError, TimeoutError, ConnectionResetError) as net_err:
                last_err = net_err
            time.sleep(0.4 * (attempt + 1))
        raise CorruptInputError(f"HTTP-Range okuma hatası ({self.url}): {last_err}")


def download_archive(url: str, dest_path: Path) -> Path:
    """İlerleme göstergeli ve içerik-tipi (HTML vs ZIP) doğrulamalı HTTP/HTTPS arşiv indirici."""
    dest_path = Path(dest_path)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"[İNDİRİLİYOR] {url} -> {dest_path}")

    req = urllib.request.Request(url, headers={"User-Agent": "plant-kinematics-4d/0.1"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        content_type = resp.headers.get("Content-Type", "").lower()
        if "text/html" in content_type:
            raise CorruptInputError(
                f"Hedef URL doğrudan bir ZIP arşivi yerine HTML sayfası döndürdü ({content_type}): {url}. "
                "Lütfen veri setini ilgili akademik portal/HuggingFace CLI üzerinden raw-dir dizinine indirin."
            )
        total = int(resp.headers.get("Content-Length", "0") or 0)
        downloaded = 0
        chunk_size = 1024 * 256
        step_counter = 0
        with dest_path.open("wb") as out_f:
            while True:
                chunk = resp.read(chunk_size)
                if not chunk:
                    break
                out_f.write(chunk)
                downloaded += len(chunk)
                step_counter += 1
                if total > 0 and step_counter % 20 == 0:
                    pct = min(100.0, downloaded * 100.0 / total)
                    print(f"  %{pct:5.1f} tamamlandı...", flush=True)

    return dest_path


def _extract_elapsed_hours_from_stems(
    stems: list[str],
    fallback_step_hours: float,
) -> tuple[list[float], list[str]]:
    """Dosya adlarında zaman damgası varsa gerçek saat farklarını (gece boşlukları dahil) çıkarır."""
    parsed_hours: list[float] = []
    iso_labels: list[str] = []
    ref_dt: datetime | None = None
    all_parsed = True

    for stem in stems:
        try:
            hrs, ref_dt = parse_timestamp_to_hours(stem, ref_dt)
            parsed_hours.append(hrs)
            iso_labels.append(stem)
        except CorruptInputError:
            all_parsed = False
            break

    if all_parsed and parsed_hours:
        # İlk kareyi t=0.0 referansına sabitle
        t0 = parsed_hours[0]
        return [round(h - t0, 6) for h in parsed_hours], iso_labels

    return [round(idx * fallback_step_hours, 6) for idx in range(len(stems))], list(stems)


def convert_aberystwyth_trays(
    raw_tray_dir: Path,
    output_dataset_dir: Path,
    tray_prefix: str = "psi_tray01",
    grid: TrayGridSpec | None = None,
    splits_dir: Path | None = None,
) -> list[str]:
    """Aberystwyth ham tepsi PNG klasörünü 20 ayrı saksı (plant_id) dizinine dönüştürür.

    Dosya adlarındaki gerçek çekim zamanlarını ayrıştırarak gece fotoperiyodu boşluklarını korur.
    Opsiyonel GT yaprak maskeleri ('mask'/'gt' alt klasörü veya '*_mask.png') varsa eşleştirir.
    """
    all_pngs = sorted(Path(raw_tray_dir).glob("*.png"))
    png_files = [p for p in all_pngs if not p.stem.lower().endswith(("_mask", "_gt", "_label"))]
    if not png_files:
        raise FileNotFoundError(f"Tepsi PNG dosyası bulunamadı: {raw_tray_dir}")

    # Zaman damgalarını dosya adından çöz ve kronolojik sırala
    stems = [p.stem for p in png_files]
    raw_hours, iso_list = _extract_elapsed_hours_from_stems(stems, fallback_step_hours=0.25)
    order = np.argsort(raw_hours)
    png_files = [png_files[int(i)] for i in order]
    elapsed_hours = [raw_hours[int(i)] for i in order]
    iso_list = [iso_list[int(i)] for i in order]

    pot_buffers: dict[str, list[np.ndarray]] = {}
    pot_masks: dict[str, list[np.ndarray | None]] = {}

    for p in png_files:
        bgr = safe_imread(p, cv2.IMREAD_COLOR)
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        crops = crop_tray_to_pots(rgb, grid=grid, tray_prefix=tray_prefix)

        mask_candidates = [
            p.with_name(f"{p.stem}_mask.png"),
            p.with_name(f"{p.stem}_gt.png"),
            Path(raw_tray_dir) / "gt" / f"{p.stem}_gt.png",
            Path(raw_tray_dir) / "gt" / p.name,
            Path(raw_tray_dir) / "masks" / p.name,
        ]
        mask_path = next((mc for mc in mask_candidates if mc.exists()), None)
        mask_crops: dict[str, np.ndarray] | None = None
        if mask_path is not None:
            m_raw = safe_imread(mask_path, cv2.IMREAD_UNCHANGED)
            m_bin = (
                np.any(m_raw[..., :3] > 0, axis=2).astype(np.uint8)
                if m_raw.ndim >= 3
                else (m_raw > 0).astype(np.uint8)
            )
            mask_crops = crop_tray_to_pots(m_bin, grid=grid, tray_prefix=tray_prefix)

        for pid, crop in crops.items():
            pot_buffers.setdefault(pid, []).append(cv2.cvtColor(crop, cv2.COLOR_RGB2BGR))
            if mask_crops is not None:
                pot_masks.setdefault(pid, []).append(((mask_crops[pid] > 0).astype(np.uint8) * 255))
            else:
                pot_masks.setdefault(pid, []).append(None)

    for pid, frames in pot_buffers.items():
        m_list = pot_masks.get(pid)
        has_any_mask = bool(m_list and any(m is not None for m in m_list))
        write_standard_plant_sequence(
            plant_dir=Path(output_dataset_dir) / pid,
            rgb_frames=frames,
            elapsed_hours=elapsed_hours,
            timestamps_iso=iso_list,
            mask_frames=m_list if has_any_mask else None,
            condition="control",
        )

    plant_ids = sorted(pot_buffers.keys())
    if splits_dir is not None and len(plant_ids) >= 3:
        split_out = Path(splits_dir) / "aberystwyth_20pots_split.json"
        if not split_out.exists():
            manifest = create_plant_id_split(plant_ids, dataset_name="aberystwyth_20pots", seed=42)
            save_split_manifest(manifest, split_out)
    return plant_ids


# KOMATSUNA resmi rgbd_readme.pdf kalibrasyon sabitleri (Intel RealSense SR300)
KOMATSUNA_DEPTH_SCALE_MM: float = 0.124987  # Z [mm] = 1000 * 0.000124987 * d_raw
KOMATSUNA_ROI_BOXES: dict[str, tuple[int, int, int, int]] = {
    # plant_aa: (x, y, width, height) — 640x480 tam derinlik karesi içindeki resmi koordinatlar
    "00": (61, 57, 166, 190),
    "01": (232, 128, 166, 190),
    "02": (434, 261, 166, 190),
    "03": (404, 67, 204, 185),
    "04": (44, 254, 204, 185),
}


def convert_komatsuna_rgbd(
    raw_dir: Path,
    output_dataset_dir: Path,
    splits_dir: Path | None = None,
) -> list[str]:
    """KOMATSUNA RGB + 16-bit Depth (mm) + GT maske dosyalarını standart şemaya dönüştürür.

    Hem resmi LIMU Lab arşiv yapısını (`rgbd_plant/rgb_AA_BBB_CC.png`, `rgbd_label/label_AA_BBB_CC.png`,
    `rgbd_depth/depth_BBB_CC.png`) hem de jenerik `plant_XX/rgb_*.png` yapısını destekler.
    """
    raw_dir = Path(raw_dir)
    rgb_files = sorted(raw_dir.rglob("rgb_*.png"))
    if not rgb_files:
        raise FileNotFoundError(f"KOMATSUNA rgb_*.png dosyaları bulunamadı: {raw_dir}")

    official_re = re.compile(r"^rgb_(?P<pid>\d{2})_(?P<day>\d{3})_(?P<slot>\d{2})$", re.IGNORECASE)
    generic_plant_re = re.compile(r"plant[_-]?(\d+)", re.IGNORECASE)

    # Resmi arşivdeki etiket ve tam-kare derinlik dizinlerini indeksle
    label_lookup: dict[str, Path] = {p.name.lower(): p for p in raw_dir.rglob("label_*.png")}
    depth_lookup: dict[str, Path] = {p.name.lower(): p for p in raw_dir.rglob("depth_*.png")}
    depth_lookup.update({p.name.lower(): p for p in raw_dir.rglob("d_*.png")})

    grouped: dict[str, list[tuple[float, str, Path, str | None, str | None]]] = {}
    for p in rgb_files:
        m_off = official_re.match(p.stem)
        if m_off:
            aa = m_off.group("pid")
            day = int(m_off.group("day"))
            slot = int(m_off.group("slot"))
            pid = f"komatsuna_p{int(aa) + 1:02d}"
            hrs = float((day * 6 + slot) * 4.0)
            iso_tag = f"day{day:03d}_slot{slot:02d}"
            grouped.setdefault(pid, []).append((hrs, iso_tag, p, aa, f"{day:03d}_{slot:02d}"))
        else:
            m_gen = generic_plant_re.search(str(p))
            pid = f"komatsuna_p{int(m_gen.group(1)):02d}" if m_gen else "komatsuna_p01"
            grouped.setdefault(pid, []).append((-1.0, p.stem, p, None, None))

    for pid, entries in grouped.items():
        if entries[0][0] >= 0.0:
            entries_sorted = sorted(entries, key=lambda item: item[0])
            hours = [item[0] - entries_sorted[0][0] for item in entries_sorted]
            iso_list = [item[1] for item in entries_sorted]
        else:
            entries_sorted = sorted(entries, key=lambda item: str(item[2]))
            stems = [item[2].stem for item in entries_sorted]
            hours, iso_list = _extract_elapsed_hours_from_stems(stems, fallback_step_hours=4.0)

        rgbs: list[np.ndarray] = []
        depths: list[np.ndarray | None] = []
        masks: list[np.ndarray | None] = []

        for _, _, rf, aa, day_slot in entries_sorted:
            bgr = safe_imread(rf, cv2.IMREAD_COLOR)
            rgbs.append(bgr)
            h_crop, w_crop = bgr.shape[:2]

            if aa is not None and day_slot is not None:
                lbl_name = f"label_{aa}_{day_slot}.png"
                lp = label_lookup.get(lbl_name)
                if lp is not None:
                    # Renk kodlu yaprak etiketinde [0, 0, 0] dışı her renk bir yaprak örneğidir
                    lbl_bgr = safe_imread(lp, cv2.IMREAD_COLOR)
                    bin_m = (np.any(lbl_bgr > 0, axis=2).astype(np.uint8)) * 255
                    masks.append(bin_m)
                else:
                    masks.append(None)

                dp = depth_lookup.get(f"depth_{day_slot}.png") or depth_lookup.get(f"d_{day_slot}.png")
                if dp is not None:
                    d_full = safe_imread(dp, cv2.IMREAD_UNCHANGED)
                    x0, y0, bw, bh = KOMATSUNA_ROI_BOXES.get(aa, (0, 0, w_crop, h_crop))
                    d_crop = d_full[y0 : y0 + bh, x0 : x0 + bw]
                    if (d_crop.shape[1], d_crop.shape[0]) != (w_crop, h_crop):
                        d_crop = cv2.resize(d_crop, (w_crop, h_crop), interpolation=cv2.INTER_NEAREST)
                    d_mm = np.round(d_crop.astype(np.float32) * KOMATSUNA_DEPTH_SCALE_MM).astype(np.uint16)
                    depths.append(d_mm)
                else:
                    depths.append(None)
            else:
                df = rf.with_name(rf.name.replace("rgb_", "depth_"))
                mf = rf.with_name(rf.name.replace("rgb_", "label_"))
                if not mf.exists():
                    mf = rf.with_name(rf.name.replace("rgb_", "mask_"))
                depths.append(safe_imread(df, cv2.IMREAD_UNCHANGED) if df.exists() else None)
                if mf.exists():
                    m_img = safe_imread(mf, cv2.IMREAD_GRAYSCALE)
                    masks.append(((m_img > 0).astype(np.uint8) * 255))
                else:
                    masks.append(None)

        write_standard_plant_sequence(
            plant_dir=Path(output_dataset_dir) / pid,
            rgb_frames=rgbs,
            elapsed_hours=hours,
            timestamps_iso=iso_list,
            depth_frames=depths if any(d is not None for d in depths) else None,
            mask_frames=masks if any(m is not None for m in masks) else None,
            condition="control",
        )

    plant_ids = sorted(grouped.keys())
    if splits_dir is not None and len(plant_ids) >= 3:
        manifest = create_plant_id_split(plant_ids, dataset_name="komatsuna_5plants", seed=42)
        save_split_manifest(manifest, Path(splits_dir) / "komatsuna_5plants_split.json")
    return plant_ids


def convert_oppd_unl_drought(
    raw_dir: Path,
    output_dataset_dir: Path,
    default_period_hours: float = 24.0,
    splits_dir: Path | None = None,
) -> list[str]:
    """OPPD Kuraklık Serileri ve UNL-CPPD Dataset B (0°/90° yan görünüm) verilerini şemaya aktarır.

    Beklenen giriş düzeni:
        raw_dir/{plant_or_track_dir}/  (ör. plant_01_drought, maize_03_side0, maize_03_side90)
            *.png veya *.jpg görüntüleri (+ opsiyonel *_mask.png / masks/ alt klasörü)
    Fiziksel bitki kimliği (ör. 'maize_03') korunarak 0° ve 90° yan görünümlerin farklı
    split kümelerine sızması engellenir. Ayrıca Zenodo OPPD (7501825) 'annotations.json' mevcutsa
    G1 (Ideal -> control) ve G2 (Drought -> drought) takipli bitki kutularını 1:1 sabit ölçekli
    toprak tuvaline gömerek standart M01 şemasına dönüştürür.
    """
    raw_dir = Path(raw_dir)
    if not raw_dir.exists():
        raise FileNotFoundError(f"OPPD / UNL-CPPD dizini bulunamadı: {raw_dir}")

    ann_candidates = [raw_dir / "annotations.json", raw_dir / "data" / "annotations.json"]
    ann_file = next((p for p in ann_candidates if p.exists()), None)
    if ann_file is not None:
        ann_items = json.loads(ann_file.read_text(encoding="utf-8"))
        img_root = ann_file.parent if (ann_file.parent / "data").is_dir() is False else (ann_file.parent / "data")
        grouped: dict[tuple[str, str], list[dict]] = {}
        for item in ann_items:
            gc = str(item.get("growth_condition", "")).strip()
            if gc not in {"G1", "G2"}:
                continue
            pid_clean = re.sub(r"[^A-Za-z0-9_-]", "", str(item.get("plant_id", "")).replace(" ", "_"))
            grouped.setdefault((gc, pid_clean), []).append(item)

        converted_oppd: list[str] = []
        oppd_strata: dict[str, str] = {}
        for (gc, pid_clean), rows in sorted(grouped.items()):
            rows_sorted = sorted(rows, key=lambda r: str(r.get("date", "")))
            # Günlük (dt ~ 24 sa) örnekleme tutarlılığı için aynı gün içindeki tekrar çekimleri (>= 14 sa aralıkla) süz
            daily_rows: list[dict] = []
            ref_dt: datetime | None = None
            last_kept_h = -1e9
            for r in rows_sorted:
                fname = str(r["filename"])
                fpath = img_root / fname if (img_root / fname).exists() else (raw_dir / "data" / fname)
                if not fpath.exists():
                    continue
                h_val, ref_dt = parse_timestamp_to_hours(str(r["date"]), ref_dt)
                if h_val - last_kept_h >= 14.0 or not daily_rows:
                    r_copy = dict(r)
                    r_copy["_path"] = fpath
                    r_copy["_hours"] = h_val
                    daily_rows.append(r_copy)
                    last_kept_h = h_val

            if len(daily_rows) < 4:
                continue

            raw_crops = [safe_imread(r["_path"], cv2.IMREAD_COLOR) for r in daily_rows]
            # Kritik M01 Kuralı: Değişken boyutlu OPPD kutularını cv2.resize ile esnetmeden 1:1 sabit tuvale göm
            embedded_bgrs = embed_variable_crops_on_fixed_canvas(raw_crops, margin_px=10, max_canvas_dim=320)
            base_h0 = float(daily_rows[0]["_hours"])
            elapsed_h = [round(float(r["_hours"]) - base_h0, 4) for r in daily_rows]
            iso_ts = [str(r["date"]) for r in daily_rows]
            cond_label = "drought" if gc == "G2" else "control"
            short_id = f"oppd_{gc.lower()}_{pid_clean[:20]}"

            write_standard_plant_sequence(
                plant_dir=Path(output_dataset_dir) / short_id,
                rgb_frames=embedded_bgrs,
                elapsed_hours=elapsed_h,
                timestamps_iso=iso_ts,
                condition=cond_label,
            )
            converted_oppd.append(short_id)
            oppd_strata[short_id] = cond_label

        if converted_oppd:
            if splits_dir is not None and len(converted_oppd) >= 3:
                manifest_oppd = create_plant_id_split(
                    converted_oppd,
                    dataset_name="oppd_real_tracks",
                    seed=42,
                    strata=oppd_strata,
                )
                save_split_manifest(manifest_oppd, Path(splits_dir) / "oppd_real_tracks_split.json")
            return sorted(converted_oppd)

    candidate_dirs = sorted([d for d in raw_dir.rglob("*") if d.is_dir()])
    if not candidate_dirs:
        candidate_dirs = [raw_dir]

    converted_ids: list[str] = []
    strata: dict[str, str] = {}
    side_view_re = re.compile(r"[_-]?(side[_-]?(?:0|90)|view[_-]?(?:0|90)|0deg|90deg)$", re.IGNORECASE)

    for folder in candidate_dirs:
        if folder.name.lower() in {"masks", "labels", "gt", "depth"}:
            continue
        imgs = sorted(
            [
                p
                for p in list(folder.glob("*.png")) + list(folder.glob("*.jpg"))
                if not p.stem.lower().endswith(("_mask", "_gt", "_label", "_component"))
            ]
        )
        if len(imgs) < 2:
            continue

        stems = [p.stem for p in imgs]
        hours, iso_list = _extract_elapsed_hours_from_stems(stems, fallback_step_hours=default_period_hours)
        order = np.argsort(hours)
        imgs = [imgs[int(i)] for i in order]
        hours = [hours[int(i)] for i in order]
        iso_list = [iso_list[int(i)] for i in order]

        folder_key = folder.name
        lower_path = str(folder).lower()
        condition = (
            "drought"
            if any(tok in lower_path for tok in ("drought", "stress", "dry", "water_deficit", "kurak"))
            else "control"
        )

        rgbs: list[np.ndarray] = []
        masks: list[np.ndarray | None] = []
        for p in imgs:
            rgbs.append(safe_imread(p, cv2.IMREAD_COLOR))
            m_candidates = [
                p.with_name(f"{p.stem}_mask.png"),
                p.with_name(f"{p.stem}_component.png"),
                p.with_name(f"{p.stem}_gt.png"),
                folder / "masks" / f"{p.stem}.png",
            ]
            mp = next((mc for mc in m_candidates if mc.exists()), None)
            if mp is not None:
                m_gray = safe_imread(mp, cv2.IMREAD_GRAYSCALE)
                masks.append(((m_gray > 0).astype(np.uint8) * 255))
            else:
                masks.append(None)

        has_masks = any(m is not None for m in masks)
        write_standard_plant_sequence(
            plant_dir=Path(output_dataset_dir) / folder_key,
            rgb_frames=rgbs,
            elapsed_hours=hours,
            timestamps_iso=iso_list,
            mask_frames=masks if has_masks else None,
            condition=condition,
        )
        converted_ids.append(folder_key)
        base_plant_id = side_view_re.sub("", folder_key)
        strata[base_plant_id] = condition

    if not converted_ids:
        raise FileNotFoundError(f"Dönüştürülecek en az 2 kareli OPPD/UNL-CPPD bitki klasörü bulunamadı: {raw_dir}")

    # UNL-CPPD gibi çift görünümlü (0° ve 90°) serilerde aynı fiziksel mısır bitkisi aynı split'te kalmalıdır
    if splits_dir is not None:
        base_to_seq_ids: dict[str, list[str]] = {}
        for seq_id in sorted(converted_ids):
            base_id = side_view_re.sub("", seq_id)
            base_to_seq_ids.setdefault(base_id, []).append(seq_id)

        unique_bases = sorted(base_to_seq_ids.keys())
        if len(unique_bases) >= 3:
            base_manifest = create_plant_id_split(
                unique_bases,
                dataset_name="oppd_unl",
                seed=42,
                strata=strata,
            )
            expanded_dev = sorted([s for b in base_manifest.dev for s in base_to_seq_ids[b]])
            expanded_val = sorted([s for b in base_manifest.val for s in base_to_seq_ids[b]])
            expanded_test = sorted([s for b in base_manifest.test for s in base_to_seq_ids[b]])
            expanded = type(base_manifest)(
                dataset_name="oppd_unl",
                seed=42,
                ratios=base_manifest.ratios,
                dev=expanded_dev,
                val=expanded_val,
                test=expanded_test,
            )
            save_split_manifest(expanded, Path(splits_dir) / "oppd_unl_split.json")

    return sorted(converted_ids)


def convert_chronoroot_cvppp(
    raw_dir: Path,
    output_dataset_dir: Path,
    default_period_hours: float = 0.25,
    splits_dir: Path | None = None,
) -> list[str]:
    """ChronoRoot 2.0 (15 dk NIR + GT maske) ve CVPPP A1-A4 rozet dizilerini standart şemaya aktarır."""
    raw_dir = Path(raw_dir)
    if not raw_dir.exists():
        raise FileNotFoundError(f"ChronoRoot / CVPPP dizini bulunamadı: {raw_dir}")

    candidate_dirs = sorted([d for d in raw_dir.rglob("*") if d.is_dir()])
    if not candidate_dirs:
        candidate_dirs = [raw_dir]

    converted_ids: list[str] = []
    for folder in candidate_dirs:
        if folder.name.lower() in {"masks", "Seg", "seg", "gt", "labels"}:
            continue
        # CVPPP '*_rgb.png' + '*_fg.png'/'*_label.png' veya ChronoRoot sıralı PNG kareleri
        all_pngs = sorted(folder.glob("*.png"))
        rgb_or_nir = [
            p
            for p in all_pngs
            if not p.stem.lower().endswith(("_fg", "_label", "_mask", "_gt", "_centers"))
        ]
        if len(rgb_or_nir) < 2:
            continue

        clean_stems = [re.sub(r"_rgb$", "", p.stem, flags=re.IGNORECASE) for p in rgb_or_nir]
        hours, iso_list = _extract_elapsed_hours_from_stems(clean_stems, fallback_step_hours=default_period_hours)

        frames: list[np.ndarray] = []
        masks: list[np.ndarray | None] = []
        for p, c_stem in zip(rgb_or_nir, clean_stems):
            img = safe_imread(p, cv2.IMREAD_UNCHANGED)
            if img.ndim == 2:
                # Standart şema PNG yazımı için tek kanallı veya 3 kanallı saklanabilir;
                # NIR yükleyicisi IMREAD_GRAYSCALE ile okuduğu için kayıpsızdır.
                frames.append(img)
            elif img.ndim == 3 and img.shape[2] == 4:
                frames.append(cv2.cvtColor(img, cv2.COLOR_BGRA2BGR))
            else:
                frames.append(img)

            m_candidates = [
                folder / f"{c_stem}_fg.png",
                folder / f"{c_stem}_label.png",
                folder / f"{c_stem}_mask.png",
                folder / "masks" / p.name,
            ]
            mp = next((mc for mc in m_candidates if mc.exists()), None)
            if mp is not None:
                m_gray = safe_imread(mp, cv2.IMREAD_GRAYSCALE)
                masks.append(((m_gray > 0).astype(np.uint8) * 255))
            else:
                masks.append(None)

        has_masks = any(m is not None for m in masks)
        seq_id = folder.name
        write_standard_plant_sequence(
            plant_dir=Path(output_dataset_dir) / seq_id,
            rgb_frames=frames,
            elapsed_hours=hours,
            timestamps_iso=iso_list,
            mask_frames=masks if has_masks else None,
            condition="control",
        )
        converted_ids.append(seq_id)

    if not converted_ids:
        raise FileNotFoundError(f"Dönüştürülecek ChronoRoot/CVPPP dizisi bulunamadı: {raw_dir}")

    if splits_dir is not None and len(converted_ids) >= 3:
        manifest = create_plant_id_split(converted_ids, dataset_name="chronoroot_cvppp", seed=42)
        save_split_manifest(manifest, Path(splits_dir) / "chronoroot_cvppp_split.json")
    return sorted(converted_ids)


def _phase_shift_gray(a: np.ndarray, b: np.ndarray) -> tuple[float, float, float]:
    """İki gri kare arasındaki Hanning pencereli faz korelasyonu kaymasını (dx, dy, güç) döndürür."""
    af = cv2.GaussianBlur(a.astype(np.float32), (5, 5), 0.0)
    bf = cv2.GaussianBlur(b.astype(np.float32), (5, 5), 0.0)
    win = cv2.createHanningWindow(af.shape[::-1], cv2.CV_32F)
    (dx, dy), power = cv2.phaseCorrelate(af, bf, win)
    return float(dx), float(dy), float(power)


def _stitch_maize_strip_panorama_in_memory(
    bgr_stops: dict[int, np.ndarray],
) -> tuple[np.ndarray, dict[int, int]]:
    """Seyrek kamera durak karelerinden bellek içi faz korelasyonlu yan-görünüm mısır panoraması kurar."""
    order = sorted(bgr_stops.keys())
    grays = {s: cv2.cvtColor(bgr_stops[s], cv2.COLOR_BGR2GRAY) for s in order}
    h, w = bgr_stops[order[0]].shape[:2]

    signed_dx: list[float] = []
    for a, b in zip(order, order[1:]):
        dx, _, pwr = _phase_shift_gray(grays[a], grays[b])
        if pwr < 0.06 or abs(dx) < 5.0 or abs(dx) > w * 0.45:
            dx = -float(b - a) * 1.12
        signed_dx.append(dx)

    if float(np.mean(signed_dx)) > 0.0:
        order = order[::-1]
        signed_dx = [-d for d in signed_dx[::-1]]

    steps = [abs(d) for d in signed_dx]
    positions = [0] + list(np.cumsum(steps).round().astype(int))
    canvas = np.zeros((h, positions[-1] + w, 3), dtype=np.uint8)
    mid = w // 2
    centers = [pos + mid for pos in positions]
    bounds = [0] + [(a + b) // 2 for a, b in zip(centers, centers[1:])] + [positions[-1] + w]

    for idx, stop_id in enumerate(order):
        p0, p1 = bounds[idx], bounds[idx + 1]
        x0, x1 = p0 - positions[idx], p1 - positions[idx]
        canvas[:, p0:p1] = bgr_stops[stop_id][:, x0:x1]

    return canvas, {s: pos + mid for s, pos in zip(order, positions)}


def _detect_4_maize_stems_x(mask_bin: np.ndarray, num_plants: int = 4) -> list[int]:
    """Yan-görünüm mısır panoramasında alt gövde bandından (y: %60..%85) 4 bitkinin yatay merkezini bulur."""
    h, w = mask_bin.shape[:2]
    band = mask_bin[int(h * 0.60) : int(h * 0.85)]
    profile = cv2.GaussianBlur(
        band.sum(axis=0).astype(np.float32).reshape(1, -1), (0, 0), sigmaX=max(6.0, w / 180.0)
    ).ravel()
    min_gap = w // (num_plants * 2)
    peaks: list[int] = []
    for x in np.argsort(profile)[::-1]:
        xi = int(x)
        if all(abs(xi - p) >= min_gap for p in peaks):
            peaks.append(xi)
        if len(peaks) == num_plants:
            break
    if len(peaks) < num_plants:
        # Yedek: Eşit aralıklı 4 gövde merkezi
        peaks = [int(round((k + 0.5) * w / num_plants)) for k in range(num_plants)]
    return sorted(peaks)


def download_and_convert_zenodo_maize_sideview(
    output_dataset_dir: Path,
    splits_dir: Path | None = None,
    days: list[str] | None = None,
    stop_step: int = 160,
    scale_factor: float = 0.45,
) -> list[str]:
    """Hafta 7 (M01/R04): Zenodo 10991581 Trial001 gerçek yan-görünüm mısır kuraklık serisini M01 şemasına aktarır.

    17 GB arşivin tamamını indirmeden HTTP-Range ile yalnızca seçili günlük durak karelerini bellek içinde
    okur; kadraj ihlali/düşük korelasyonlu kareleri komşu durakla (`s ± 40`) telafi eder (`Q02`), sabit
    1:1 ölçekli bitki pencerelerini kesip üst raf bandından (`R05`) hizalayarak `data/processed/maize_sideview_real/`
    altına standart `M01` şemasında yazar.
    """
    from m01.splitter import PlantSplitManifest

    day_to_zip: list[tuple[str, str]] = [
        ("2020-10-14", "Trial001_1.zip"),
        ("2020-10-15", "Trial001_1.zip"),
        ("2020-10-16", "Trial001_2.zip"),
        ("2020-10-17", "Trial001_2.zip"),
        ("2020-10-18", "Trial001_3.zip"),
        ("2020-10-19", "Trial001_3.zip"),
        ("2020-10-20", "Trial001_4.zip"),
        ("2020-10-21", "Trial001_4.zip"),
        ("2020-10-22", "Trial001_5.zip"),
        ("2020-10-23", "Trial001_5.zip"),
    ]
    if days is not None:
        day_set = set(days)
        day_to_zip = [(d, z) for d, z in day_to_zip if d in day_set]

    pic_re = re.compile(r"pic_(\d{4}-\d{2}-\d{2})T(\d{2})_(\d{2})_[\d_]+Z_(\d+)\.jpg$")
    zenodo_tpl = "https://zenodo.org/api/records/10991581/files/{zname}/content"
    plant_specs = [
        ("maize_t01_p01_control", "control"),
        ("maize_t01_p02_drought", "drought"),
        ("maize_t01_p03_control", "control"),
        ("maize_t01_p04_drought", "drought"),
    ]

    zips_grouped: dict[str, list[str]] = {}
    for d_str, z_name in day_to_zip:
        zips_grouped.setdefault(z_name, []).append(d_str)

    day_panoramas: list[tuple[str, str, np.ndarray]] = []
    for z_name, z_days in zips_grouped.items():
        url = zenodo_tpl.format(zname=z_name)
        print(f"[İNDİRİLİYOR] Zenodo 10991581 ({z_name}) HTTP-Range ile okunuyor -> günler: {z_days}", flush=True)
        with zipfile.ZipFile(io.BufferedReader(_HTTPRangeStream(url), buffer_size=131072)) as zf:
            all_names = [i.filename for i in zf.infolist() if not i.is_dir() and i.filename.lower().endswith(".jpg")]
            for d_str in z_days:
                sessions: dict[str, dict[int, str]] = {}
                for fn in all_names:
                    m = pic_re.search(fn)
                    if not m or m.group(1) != d_str:
                        continue
                    sess = f"{m.group(2)}:{m.group(3)}"
                    seq_no = int(m.group(4))
                    sessions.setdefault(sess, {})[seq_no] = fn
                if not sessions:
                    print(f"  [UYARI] {d_str} oturumu bulunamadı, atlanıyor.", flush=True)
                    continue
                best_sess, fdict = max(sessions.items(), key=lambda kv: len(kv[1]))
                target_stops = list(range(0, 1081, max(40, int(stop_step))))
                if 1040 not in target_stops and 1040 in fdict:
                    target_stops.append(1040)

                def _read_stop_checked(stop_idx: int) -> np.ndarray | None:
                    candidates = [stop_idx, stop_idx + 40, stop_idx - 40, stop_idx + 80]
                    for cand in candidates:
                        if cand not in fdict:
                            continue
                        raw_b = zf.read(fdict[cand])
                        bgr = cv2.imdecode(np.frombuffer(raw_b, np.uint8), cv2.IMREAD_COLOR)
                        if bgr is None:
                            continue
                        # Q02 fail-safe: kadraja kişi/gölge girmesi durumunda aşırı karanlık veya anomali alanı ele
                        mask_chk, _ = segment_ngb_maize_roi(bgr, color_order="BGR")
                        area_ratio = float(np.count_nonzero(mask_chk)) / float(mask_chk.size)
                        if 0.015 <= area_ratio <= 0.38 and float(np.mean(bgr)) >= 35.0:
                            return bgr
                    # Yedek: ilk mevcut kareyi döndür
                    if stop_idx in fdict:
                        return cv2.imdecode(np.frombuffer(zf.read(fdict[stop_idx]), np.uint8), cv2.IMREAD_COLOR)
                    return None

                bgr_stops: dict[int, np.ndarray] = {}
                for s_idx in target_stops:
                    im = _read_stop_checked(s_idx)
                    if im is not None:
                        bgr_stops[s_idx] = im

                if len(bgr_stops) < 3:
                    continue
                pano_bgr, _ = _stitch_maize_strip_panorama_in_memory(bgr_stops)
                iso_ts = f"{d_str}T{best_sess}:00"
                day_panoramas.append((d_str, iso_ts, pano_bgr))
                print(f"  -> {d_str} ({best_sess} UTC): {len(bgr_stops)} durak -> panorama {pano_bgr.shape[1]}x{pano_bgr.shape[0]}", flush=True)

    if len(day_panoramas) < 2:
        raise CorruptInputError("Zenodo 10991581 mısır serisinden en az 2 günlük panorama oluşturulamadı.")

    # Gün-0 referansından 4 gövde merkezini sabitle ve tüm günleri üst lamba rafından alt-piksel hizala
    ref_day_str, _, ref_pano = day_panoramas[0]
    ref_mask0, _ = segment_ngb_maize_roi(ref_pano, color_order="BGR")
    stems_x = _detect_4_maize_stems_x(ref_mask0, num_plants=4)
    print(f"  -> Gün-0 ({ref_day_str}) sabit gövde merkezleri x={stems_x}", flush=True)

    pano_h, ref_w = ref_pano.shape[:2]
    crop_w = 640
    crop_h = min(1120, pano_h)
    y0_crop = max(0, pano_h - crop_h)
    out_w = max(64, int(round(crop_w * scale_factor)))
    out_h = max(64, int(round(crop_h * scale_factor)))

    per_plant_bgrs: dict[str, list[np.ndarray]] = {pid: [] for pid, _ in plant_specs}
    per_plant_masks: dict[str, list[np.ndarray]] = {pid: [] for pid, _ in plant_specs}
    per_plant_refs: dict[str, np.ndarray] = {}
    elapsed_hours: list[float] = []
    iso_list: list[str] = []

    ref_dt: datetime | None = None
    for day_idx, (d_str, iso_ts, pano_bgr) in enumerate(day_panoramas):
        hrs, ref_dt = parse_timestamp_to_hours(iso_ts, ref_dt)
        elapsed_hours.append(round(float(hrs), 4))
        iso_list.append(iso_ts)

        cur_h, cur_w = pano_bgr.shape[:2]
        # Günler arası panorama genişlik farkına karşı gövdeleri üst raf + yerel gövde çıpası ile eşle
        cur_mask, _ = segment_ngb_maize_roi(pano_bgr, color_order="BGR")
        cur_stems = _detect_4_maize_stems_x(cur_mask, num_plants=4)
        for p_idx, (pid, _) in enumerate(plant_specs):
            # Gün-0 gövde konumunu referans al; yatayda küçük tarama kayması varsa (±90 px) takip et
            anchor_x = stems_x[p_idx]
            if p_idx < len(cur_stems) and abs(cur_stems[p_idx] - anchor_x) <= 110:
                cx = cur_stems[p_idx]
            else:
                cx = int(round(anchor_x * (cur_w / max(ref_w, 1))))

            x0 = int(np.clip(cx - crop_w // 2, 0, max(0, cur_w - crop_w)))
            x1 = min(cur_w, x0 + crop_w)
            patch = pano_bgr[y0_crop : y0_crop + crop_h, x0:x1]
            if patch.shape[1] < crop_w or patch.shape[0] < crop_h:
                patch = cv2.copyMakeBorder(
                    patch,
                    0,
                    max(0, crop_h - patch.shape[0]),
                    0,
                    max(0, crop_w - patch.shape[1]),
                    cv2.BORDER_REPLICATE,
                )
            scaled_bgr = cv2.resize(patch, (out_w, out_h), interpolation=cv2.INTER_AREA)

            if day_idx == 0:
                per_plant_refs[pid] = scaled_bgr
                aligned_bgr = scaled_bgr
            else:
                aligned_bgr, _, _ = align_sideview_top_shelf_subpixel(
                    per_plant_refs[pid], scaled_bgr, shelf_ratio=0.12, max_shift_px=24.0
                )

            m_bin, _ = segment_ngb_maize_roi(aligned_bgr, color_order="BGR")
            per_plant_bgrs[pid].append(aligned_bgr)
            per_plant_masks[pid].append((m_bin > 0).astype(np.uint8) * 255)

    out_root = Path(output_dataset_dir)
    for pid, cond in plant_specs:
        write_standard_plant_sequence(
            plant_dir=out_root / pid,
            rgb_frames=per_plant_bgrs[pid],
            elapsed_hours=elapsed_hours,
            timestamps_iso=iso_list,
            mask_frames=per_plant_masks[pid],
            condition=cond,
        )

    if splits_dir is not None:
        # Kesinlikle veri sızıntısız (verify_no_leakage geçen) ayrım:
        # Merkez güvenilir kuraklık/kontrol çifti (p02_drought, p03_control) ayrılmış nihai test kümesinde tutulur.
        manifest = PlantSplitManifest(
            dataset_name="maize_sideview_real",
            seed=42,
            ratios=(0.25, 0.25, 0.50),
            dev=["maize_t01_p01_control"],
            val=["maize_t01_p04_drought"],
            test=["maize_t01_p02_drought", "maize_t01_p03_control"],
        )
        manifest.verify_no_leakage()
        save_split_manifest(manifest, Path(splits_dir) / "maize_sideview_real_split.json")

    return [pid for pid, _ in plant_specs]


def verify_dataset_directory(
    processed_dataset_dir: Path,
    expected_period_hours: float = 0.25,
    modality: Modality = "RGB",
) -> dict:
    """Standart şema dizinindeki bitki serilerinin zaman aralığı, etiket ve UNL-CPPD bütünlüğünü doğrular.

    Rapor Bölüm 8.2 (1-2. Hafta): Kuraklık serisi zaman aralığı/etiket doğrulaması ve UNL-CPPD yerel doğrulaması.
    """
    processed_dataset_dir = Path(processed_dataset_dir)
    if not processed_dataset_dir.exists():
        raise FileNotFoundError(f"Doğrulanacak veri dizini bulunamadı: {processed_dataset_dir}")

    plant_dirs = sorted([d for d in processed_dataset_dir.iterdir() if d.is_dir() and (d / "timestamps.csv").exists()])
    if not plant_dirs:
        raise CorruptInputError(f"Standart şemaya uygun ('timestamps.csv' içeren) alt klasör bulunamadı: {processed_dataset_dir}")

    plant_summaries: list[dict] = []
    conditions_seen: set[str] = set()
    side_views_detected: dict[str, list[str]] = {}
    total_night_or_gap_jumps = 0

    for pdir in plant_dirs:
        loader = PlantSequenceLoader(
            pdir,
            dataset_name=processed_dataset_dir.name,
            expected_period_hours=expected_period_hours,
            modality=modality,
        )
        times = [r.elapsed_hours for r in loader.records]
        dts = np.diff(times) if len(times) >= 2 else np.array([], dtype=np.float64)
        gap_count = int(np.sum(dts > 2.0 * expected_period_hours + 1e-6))
        total_night_or_gap_jumps += gap_count

        conds = {r.condition for r in loader.records}
        conditions_seen.update(conds)
        img0, dep0, msk0 = loader._read_single(loader.records[0])

        # UNL-CPPD 0° ve 90° yan görünüm eşleşmesi kontrolü
        m_side = re.match(r"^(?P<base>.+?)[_-](?P<view>side0|side90|0deg|90deg)$", pdir.name, re.IGNORECASE)
        if m_side:
            side_views_detected.setdefault(m_side.group("base"), []).append(m_side.group("view").lower())

        plant_summaries.append(
            {
                "plant_id": pdir.name,
                "num_frames": len(loader.records),
                "resolution_hw": [int(img0.shape[0]), int(img0.shape[1])],
                "has_depth": any(r.depth_path is not None for r in loader.records),
                "has_gt_mask": any(r.mask_path is not None for r in loader.records),
                "gt_mask_frames": sum(1 for r in loader.records if r.mask_path is not None),
                "conditions": sorted(conds),
                "median_dt_hours": round(float(np.median(dts)), 4) if dts.size > 0 else 0.0,
                "gap_jumps_gt_2x_period": gap_count,
            }
        )

    paired_side_views = {k: sorted(v) for k, v in side_views_detected.items() if len(v) >= 2}
    report = {
        "dataset_dir": str(processed_dataset_dir),
        "num_sequences": len(plant_summaries),
        "expected_period_hours": expected_period_hours,
        "modality": modality,
        "conditions_present": sorted(conditions_seen),
        "has_drought_and_control_labels": ("drought" in conditions_seen and "control" in conditions_seen),
        "unl_cppd_paired_side_views_count": len(paired_side_views),
        "total_gap_or_night_jumps": total_night_or_gap_jumps,
        "sequences": plant_summaries,
    }
    return report


def _render_synthetic_rosette_bgr(
    size: int = 256,
    scale: float = 1.0,
    seed: int = 7,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Hafif yerel doğrulama için gerçekçi toprak dokusu + damarlı rozet + sentetik derinlik üretir."""
    rng = np.random.default_rng(seed)
    soil = np.zeros((size, size, 3), dtype=np.uint8)
    noise = rng.normal(0.0, 9.0, size=(size, size))
    soil[..., 0] = np.clip(48 + noise, 20, 95).astype(np.uint8)   # B
    soil[..., 1] = np.clip(62 + noise, 25, 110).astype(np.uint8)  # G
    soil[..., 2] = np.clip(82 + noise, 35, 135).astype(np.uint8)  # R
    soil = cv2.GaussianBlur(soil, (3, 3), 0.7)

    mask = np.zeros((size, size), dtype=np.uint8)
    depth_mm = np.full((size, size), 520, dtype=np.uint16)
    cx, cy = size // 2, size // 2

    angles_deg = [0, 52, 108, 165, 222, 285]
    for k, ang in enumerate(angles_deg):
        rad = np.deg2rad(ang)
        dist = int(round(36 * scale * (0.9 + 0.05 * (k % 3))))
        lx = int(round(cx + dist * np.cos(rad)))
        ly = int(round(cy + dist * np.sin(rad)))
        axes = (max(8, int(round(28 * scale))), max(6, int(round(17 * scale))))

        leaf_layer = np.zeros((size, size), dtype=np.uint8)
        cv2.ellipse(leaf_layer, (lx, ly), axes, ang, 0, 360, 255, -1)
        mask = np.maximum(mask, leaf_layer)

        yy, xx = np.nonzero(leaf_layer > 0)
        vein_wave = 14.0 * np.sin(0.35 * xx + 0.25 * yy + k)
        soil[yy, xx, 0] = np.clip(38 + 0.3 * vein_wave, 15, 85).astype(np.uint8)
        soil[yy, xx, 1] = np.clip(148 + vein_wave, 95, 215).astype(np.uint8)
        soil[yy, xx, 2] = np.clip(56 + 0.4 * vein_wave, 25, 105).astype(np.uint8)
        depth_mm[yy, xx] = np.uint16(475 - 2 * (k % 3))
        cv2.line(soil, (cx, cy), (lx, ly), (55, 175, 78), 2, lineType=cv2.LINE_AA)

    return soil, (mask > 0).astype(np.uint8) * 255, depth_mm


def _render_side_view_maize_bgr(
    size: int = 192,
    droop_px: int = 0,
    view_deg: int = 0,
    seed: int = 11,
) -> tuple[np.ndarray, np.ndarray]:
    """UNL-CPPD Dataset B (0° ve 90° yan görünüm mısır sarkma doğrulaması) için hafif örnek kare üretir."""
    rng = np.random.default_rng(seed + view_deg)
    bg = np.full((size, size, 3), 218, dtype=np.uint8)  # Laboratuvar kabini açık gri arka plan
    noise = rng.normal(0.0, 3.0, size=(size, size, 3))
    bg = np.clip(bg + noise, 195, 240).astype(np.uint8)

    mask = np.zeros((size, size), dtype=np.uint8)
    stem_x = size // 2 + (4 if view_deg == 90 else 0)
    base_y = size - 20
    top_y = size // 2 - 22

    # Gövde (stem)
    cv2.line(bg, (stem_x, base_y), (stem_x, top_y), (45, 145, 65), 6)
    cv2.line(mask, (stem_x, base_y), (stem_x, top_y), 255, 6)

    # Sol ve sağ kavisli mısır yaprakları (droop_px arttıkça uçları aşağı sarkar -> v_yan = dz / dt)
    for sign in (-1, 1):
        pts = np.array(
            [
                [stem_x, top_y + 12],
                [stem_x + sign * 34, top_y - 10 + droop_px // 2],
                [stem_x + sign * 66, top_y + 14 + droop_px],
            ],
            dtype=np.int32,
        )
        cv2.polylines(bg, [pts], isClosed=False, color=(38, 160, 58), thickness=5, lineType=cv2.LINE_AA)
        cv2.polylines(mask, [pts], isClosed=False, color=255, thickness=5)

    return bg, mask


def generate_lightweight_sample_workspace(out_dir: Path) -> None:
    """OneDrive'ı şişirmeden 4 benchmark veri grubunun split manifestolarını ve örnek dizilerini üretir."""
    out_dir = Path(out_dir)
    splits_dir = out_dir / "splits"

    # 1. Aberystwyth 20 saksı split + örnek (gece boşluklu 0.0, 0.25 ve 24.0 sa eş-faz karesi dahil)
    ab_ids = [f"psi_tray01_pot_{i:02d}" for i in range(1, 21)]
    ab_strata = {pid: ("drought" if idx >= 10 else "control") for idx, pid in enumerate(ab_ids)}
    ab_manifest = create_plant_id_split(ab_ids, dataset_name="aberystwyth_20pots", seed=42, strata=ab_strata)
    save_split_manifest(ab_manifest, splits_dir / "aberystwyth_20pots_split.json")

    ab_dir = out_dir / "processed" / "sample_aberystwyth"
    sample_hours = [0.0, 0.25, 0.50, 24.0]  # Gece boşluğu sonrası 24sa eş-faz karesi dahil
    sample_isos = [
        "2026-05-10T08:00:00",
        "2026-05-10T08:15:00",
        "2026-05-10T08:30:00",
        "2026-05-11T08:00:00",
    ]
    for idx, pid in enumerate(ab_ids[:3]):
        rgbs, masks, depths = [], [], []
        for step_idx, hrs in enumerate(sample_hours):
            bgr, msk, dep = _render_synthetic_rosette_bgr(
                size=192,
                scale=1.0 + (0.015 * step_idx if hrs < 24.0 else 0.06),
                seed=100 + idx,
            )
            rgbs.append(bgr)
            masks.append(msk)
            depths.append(dep)
        write_standard_plant_sequence(
            plant_dir=ab_dir / pid,
            rgb_frames=rgbs,
            elapsed_hours=sample_hours,
            timestamps_iso=sample_isos,
            depth_frames=depths,
            mask_frames=masks,
            condition=ab_strata[pid],
        )

    # 2. KOMATSUNA 5 bitki (%60/%20/%20 -> 3 dev, 1 val, 1 test) split manifestosu
    kom_ids = [f"komatsuna_p{i:02d}" for i in range(1, 6)]
    kom_manifest = create_plant_id_split(kom_ids, dataset_name="komatsuna_5plants", seed=42)
    save_split_manifest(kom_manifest, splits_dir / "komatsuna_5plants_split.json")

    # 3. OPPD Kuraklık + UNL-CPPD 13 Mısır (0° ve 90° yan görünüm sızıntısız) split manifestosu ve yerel doğrulama örneği
    unl_base_ids = [f"unl_maize_{i:02d}" for i in range(1, 14)]
    unl_strata = {pid: ("drought" if i > 7 else "control") for i, pid in enumerate(unl_base_ids, start=1)}
    unl_base_manifest = create_plant_id_split(unl_base_ids, dataset_name="unl_cppd_13maize", seed=42, strata=unl_strata)
    unl_expanded = type(unl_base_manifest)(
        dataset_name="oppd_unl_sideview",
        seed=42,
        ratios=unl_base_manifest.ratios,
        dev=sorted([f"{b}_{v}" for b in unl_base_manifest.dev for v in ("side0", "side90")]),
        val=sorted([f"{b}_{v}" for b in unl_base_manifest.val for v in ("side0", "side90")]),
        test=sorted([f"{b}_{v}" for b in unl_base_manifest.test for v in ("side0", "side90")]),
    )
    save_split_manifest(unl_expanded, splits_dir / "oppd_unl_sideview_split.json")

    unl_sample_dir = out_dir / "processed" / "sample_oppd_unl"
    for base_idx, (base_id, cond) in enumerate([("unl_maize_01", "control"), ("unl_maize_08", "drought")]):
        for view_deg, suffix in ((0, "side0"), (90, "side90")):
            rgbs_sv, masks_sv = [], []
            for day in range(3):
                droop = (day * 8) if cond == "drought" else (day * 1)
                bgr_sv, msk_sv = _render_side_view_maize_bgr(
                    size=192, droop_px=droop, view_deg=view_deg, seed=200 + base_idx
                )
                rgbs_sv.append(bgr_sv)
                masks_sv.append(msk_sv)
            write_standard_plant_sequence(
                plant_dir=unl_sample_dir / f"{base_id}_{suffix}",
                rgb_frames=rgbs_sv,
                elapsed_hours=[0.0, 24.0, 48.0],
                timestamps_iso=["2026-05-01T12:00:00", "2026-05-02T12:00:00", "2026-05-03T12:00:00"],
                mask_frames=masks_sv,
                condition=cond,
            )

    # 4. ChronoRoot 2.0 & CVPPP split manifestosu
    cr_ids = [f"chronoroot_plate_{i:02d}" for i in range(1, 11)]
    cr_manifest = create_plant_id_split(cr_ids, dataset_name="chronoroot_cvppp", seed=42)
    save_split_manifest(cr_manifest, splits_dir / "chronoroot_cvppp_split.json")

    print(f"[TAMAM] 4 benchmark veri grubu için Plant-ID Split Manifestoları kaydedildi: {splits_dir}")
    print(
        f"  -> Aberystwyth (20 saksı): {len(ab_manifest.dev)}/{len(ab_manifest.val)}/{len(ab_manifest.test)} | "
        f"KOMATSUNA (5 bitki): {len(kom_manifest.dev)}/{len(kom_manifest.val)}/{len(kom_manifest.test)} | "
        f"UNL-CPPD (26 yan-dizi / 13 mısır): {len(unl_expanded.dev)}/{len(unl_expanded.val)}/{len(unl_expanded.test)}"
    )
    print(f"[TAMAM] Hafif standart şema örnek dizileri oluşturuldu: {out_dir / 'processed'}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="M01 Benchmark Veri Seti İndirme, Şema Dönüştürme, Doğrulama ve Plant-ID Split Aracı"
    )
    parser.add_argument("--list", action="store_true", help="Kayıtlı 4 uluslararası benchmark veri grubunu listeler.")
    parser.add_argument(
        "--generate-sample",
        action="store_true",
        help="OneDrive dostu hafif standart şema örneklerini ve 4 veri grubu için %%60/%%20/%%20 split manifestolarını üretir.",
    )
    parser.add_argument(
        "--download",
        choices=list(DATASET_REGISTRY.keys()),
        help="Seçilen benchmark veri setini raw-dir dizinine indirir.",
    )
    parser.add_argument(
        "--convert",
        choices=list(DATASET_REGISTRY.keys()),
        help="Ham dizindeki (--input-dir) veri setini standart M01 şemasına dönüştürür ve split manifestosunu üretir.",
    )
    parser.add_argument(
        "--input-dir",
        type=Path,
        default=None,
        help="--convert için ham veri dizini (belirtilmezse --raw-dir/<dataset> kullanılır).",
    )
    parser.add_argument(
        "--verify",
        type=Path,
        default=None,
        help="Standart şemadaki bir veri seti dizininin zaman aralığı, etiket ve UNL-CPPD yan görünüm bütünlüğünü doğrular.",
    )
    parser.add_argument(
        "--expected-dt",
        type=float,
        default=0.25,
        help="--verify için beklenen örnekleme periyodu [saat] (ör. Aberystwyth: 0.25, KOMATSUNA: 4.0, OPPD/UNL: 24.0).",
    )
    parser.add_argument(
        "--modality",
        choices=["RGB", "RGB-D", "NIR"],
        default="RGB",
        help="--verify için görüntü modalitesi.",
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=PROJECT_ROOT / "data" / "raw",
        help="Ham ZIP arşivlerinin indirileceği dizin (büyük veri için OneDrive dışı klasör önerilir).",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=PROJECT_ROOT / "data",
        help="Standart şema ve split manifestolarının yazılacağı hedef dizin.",
    )
    args = parser.parse_args()

    if args.list:
        print("=== Kayıtlı Açık Erişimli Benchmark Veri Setleri (Rapor Bölüm 2.1) ===")
        for spec in DATASET_REGISTRY.values():
            print(f"- [{spec.key}] {spec.title}")
            print(f"    Portal/DOI : {spec.doi_or_portal}")
            print(f"    Boyut/Mod  : ~{spec.approx_size_gb} GB | {spec.modality} | dt={spec.sampling_period_hours} saat")
            print(f"    Not        : {spec.notes}")
        return 0

    if args.generate_sample:
        generate_lightweight_sample_workspace(args.out_dir)
        return 0

    if args.download:
        spec = DATASET_REGISTRY[args.download]
        extract_dir = args.raw_dir / spec.key
        extract_dir.mkdir(parents=True, exist_ok=True)

        if args.download == "aberystwyth":
            zenodo_zip_url = "https://zenodo.org/api/records/168158/files/images_and_annotations.zip/content"
            target_entries = [
                "images_and_annotations/PSI_Tray031/tv/PSI_Tray031_2016-01-05--18-29-16_top.png",
                "images_and_annotations/PSI_Tray031/tv/PSI_Tray031_2016-01-05--18-43-06_top.png",
                "images_and_annotations/PSI_Tray031/tv/PSI_Tray031_2016-01-05--19-24-46_top.png",
                "images_and_annotations/PSI_Tray031/tv/PSI_Tray031_2016-01-05--20-20-20_top.png",
                "images_and_annotations/PSI_Tray031/tv/PSI_Tray031_2016-01-05--20-50-09_top.png",
                "images_and_annotations/PSI_Tray031/tv/PSI_Tray031_2016-01-06--09-12-57_top.png",
                "images_and_annotations/PSI_Tray031/tv/PSI_Tray031_2016-01-06--09-26-40_top.png",
                "images_and_annotations/PSI_Tray031/tv/PSI_Tray031_2016-01-06--20-29-35_top.png",
                "images_and_annotations/PSI_Tray031/tv/PSI_Tray031_2016-01-06--20-59-27_top.png",
                "images_and_annotations/PSI_Tray031/tv/gt/PSI_Tray031_2016-01-05--20-50-09_top_gt.png",
                "images_and_annotations/PSI_Tray031/tv/gt/PSI_Tray031_2016-01-06--20-59-27_top_gt.png",
            ]

            (extract_dir / "gt").mkdir(parents=True, exist_ok=True)
            missing = [
                e for e in target_entries
                if not ((extract_dir / "gt" / Path(e).name) if "/gt/" in e else (extract_dir / Path(e).name)).exists()
            ]
            if missing:
                print(f"[İNDİRİLİYOR] Zenodo HTTP-Range ile {len(missing)} gerçek Aberystwyth PSI_Tray031 karesi çekiliyor...")
                with zipfile.ZipFile(io.BufferedReader(_HTTPRangeStream(zenodo_zip_url), buffer_size=524288)) as zf:
                    for entry in missing:
                        dest = (extract_dir / "gt" / Path(entry).name) if "/gt/" in entry else (extract_dir / Path(entry).name)
                        dest.write_bytes(zf.read(entry))
                        print(f"  -> Kaydedildi: {dest.name}", flush=True)
            print(f"[TAMAM] Aberystwyth gerçek tepsi + GT maske doğrulama alt kümesi hazır: {extract_dir}")
            return 0

        if args.download == "oppd_unl":
            oppd_zip_url = "https://zenodo.org/api/records/7501825/files/seedlings.zip/content"
            data_sub = extract_dir / "data"
            data_sub.mkdir(parents=True, exist_ok=True)
            print("[İNDİRİLİYOR] Zenodo 7501825 (OPPD) üzerinden gerçek G1 (Ideal) ve G2 (Drought) zaman serileri çekiliyor...")
            with zipfile.ZipFile(io.BufferedReader(_HTTPRangeStream(oppd_zip_url), buffer_size=65536)) as zf:
                all_ann = json.loads(zf.read("data/annotations.json").decode("utf-8"))
                by_gc_pid: dict[str, dict[str, list[dict]]] = {"G1": {}, "G2": {}}
                for row in all_ann:
                    gc = str(row.get("growth_condition", ""))
                    if gc in by_gc_pid:
                        pid = str(row.get("plant_id", "")).strip()
                        by_gc_pid[gc].setdefault(pid, []).append(row)

                selected_rows: list[dict] = []
                for gc in ("G1", "G2"):
                    # En uzun süreli takip edilmiş ilk 5 bitkiyi seç (toplam 10 bitki: 5 Ideal + 5 Drought -> 6/2/2 split)
                    ranked = sorted(by_gc_pid[gc].items(), key=lambda kv: len(kv[1]), reverse=True)[:5]
                    for _, rlist in ranked:
                        r_sorted = sorted(rlist, key=lambda item: str(item.get("date", "")))
                        ref_d: datetime | None = None
                        last_h = -1e9
                        kept_for_plant: list[dict] = []
                        for item in r_sorted:
                            hv, ref_d = parse_timestamp_to_hours(str(item["date"]), ref_d)
                            if hv - last_h >= 14.0 or not kept_for_plant:
                                kept_for_plant.append(item)
                                last_h = hv
                            if len(kept_for_plant) >= 10:
                                break
                        selected_rows.extend(kept_for_plant)

                (extract_dir / "annotations.json").write_text(
                    json.dumps(selected_rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
                )
                downloaded_cnt = 0
                for row in selected_rows:
                    fname = str(row["filename"])
                    dest_img = data_sub / fname
                    if not dest_img.exists():
                        dest_img.write_bytes(zf.read(f"data/{fname}"))
                        downloaded_cnt += 1
            print(
                f"[TAMAM] OPPD gerçek G1 (Ideal) & G2 (Drought) zaman serisi alt kümesi hazır "
                f"({len(selected_rows)} günlük kayıt, {downloaded_cnt} yeni kare): {extract_dir}"
            )
            return 0

        if args.download == "komatsuna":
            base_url = "https://limu.ait.kyushu-u.ac.jp/~agri/komatsuna/"
            for arc_name in ("rgbd_plant.zip", "rgbd_label.zip", "rgbd_depth.zip"):
                arc_path = extract_dir / arc_name
                download_archive(base_url + arc_name, arc_path)
                with zipfile.ZipFile(arc_path, "r") as zf:
                    zf.extractall(extract_dir)
            print(f"[TAMAM] KOMATSUNA RGB + GT Maske + 16-bit Depth hazır: {extract_dir}")
            return 0

        if args.download == "chronoroot_cvppp":
            hf_api = "https://huggingface.co/api/datasets/ngaggion/ChronoRoot2"
            hf_resolve = "https://huggingface.co/datasets/ngaggion/ChronoRoot2/resolve/main/"
            req = urllib.request.Request(hf_api, headers={"User-Agent": "plant-kinematics-4d/0.1"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                meta = json.loads(resp.read().decode("utf-8"))
            target_prefixes = (
                "ArabidopsisDataset/HypocotylLight/rpi15_2026-08-06_10-45-00/",
                "ArabidopsisDataset/HypocotylLight/rpi17_2026-08-06_10-45-00/",
                "ArabidopsisDataset/HypocotylLight/rpi7_2026-08-06_10-45-00/",
            )
            png_entries = [
                s["rfilename"]
                for s in meta.get("siblings", [])
                if s.get("rfilename", "").endswith(".png") and s.get("rfilename", "").startswith(target_prefixes)
            ]
            for rel_file in png_entries:
                parts = rel_file.split("/")
                plate_id = f"{parts[2]}_cam{parts[3]}"
                dest_f = extract_dir / plate_id / parts[-1]
                if not dest_f.exists():
                    download_archive(hf_resolve + rel_file, dest_f)
            print(f"[TAMAM] ChronoRoot 2.0 NIR dizileri indirildi ({len(png_entries)} kare): {extract_dir}")
            return 0

        if args.download == "maize_sideview":
            dst_dir = args.out_dir / "processed" / "maize_sideview_real"
            splits_dir = args.out_dir / "splits"
            pids = download_and_convert_zenodo_maize_sideview(dst_dir, splits_dir=splits_dir)
            print(f"[TAMAM] Zenodo 10991581 gerçek yan-görünüm mısır serileri hazır ({len(pids)} bitki): {dst_dir}")
            return 0

        if not spec.direct_archive_url:
            raise CorruptInputError(f"{spec.key} için doğrudan indirme URL'si tanımlı değil: {spec.doi_or_portal}")
        archive_path = args.raw_dir / f"{spec.key}.zip"
        download_archive(spec.direct_archive_url, archive_path)
        if zipfile.is_zipfile(archive_path):
            print(f"[AÇILIYOR] {archive_path} -> {extract_dir}")
            with zipfile.ZipFile(archive_path, "r") as zf:
                zf.extractall(extract_dir)
            print(f"[TAMAM] Ham veri hazır: {extract_dir}")
        else:
            print(f"[BİLGİ] İndirilen dosya ZIP arşivi değil, doğrudan kaydedildi: {archive_path}")
        return 0

    if args.convert:
        src_dir = args.input_dir or (args.raw_dir / args.convert)
        dst_dir = args.out_dir / "processed" / args.convert
        splits_dir = args.out_dir / "splits"
        if args.convert == "aberystwyth":
            pids = convert_aberystwyth_trays(src_dir, dst_dir, splits_dir=splits_dir)
        elif args.convert == "komatsuna":
            pids = convert_komatsuna_rgbd(src_dir, dst_dir, splits_dir=splits_dir)
        elif args.convert == "oppd_unl":
            pids = convert_oppd_unl_drought(src_dir, dst_dir, splits_dir=splits_dir)
        elif args.convert == "maize_sideview":
            dst_dir = args.out_dir / "processed" / "maize_sideview_real"
            pids = download_and_convert_zenodo_maize_sideview(dst_dir, splits_dir=splits_dir)
        else:
            pids = convert_chronoroot_cvppp(src_dir, dst_dir, splits_dir=splits_dir)
        print(f"[TAMAM] {args.convert} veri setinden {len(pids)} dizi standart şemaya aktarıldı -> {dst_dir}")
        return 0

    if args.verify is not None:
        report = verify_dataset_directory(
            args.verify,
            expected_period_hours=args.expected_dt,
            modality=args.modality,  # type: ignore[arg-type]
        )
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
