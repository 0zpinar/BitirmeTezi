"""Standart Veri Şeması Okuyucu/Yazıcı ve Zaman Damgası Doğrulayıcı (Bölüm 2.2 Adım 2).

Ortak dizin yapısı:
    data/{dataset_name}/{plant_id}/
        rgb_0000.png
        depth_0000.png   (opsiyonel, 16-bit PNG mm)
        mask_0000.png    (opsiyonel, uint8 GT maske)
        timestamps.csv   (frame_id,timestamp_iso,elapsed_hours,condition)
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import re
from typing import Iterator

import cv2
import numpy as np

from common.contracts import Modality, RawFramePair
from common.errors import CorruptInputError

_FILENAME_TS_PATTERN = re.compile(
    r"(?P<year>\d{4})[-_](?P<month>\d{2})[-_](?P<day>\d{2})[T_\- ]+(?P<hour>\d{2})[-_:](?P<minute>\d{2})(?:[-_:](?P<second>\d{2}))?"
)


@dataclass(slots=True)
class FrameRecord:
    """Standart şemadaki tekil zaman adımı kaydı."""

    frame_id: str
    rgb_path: Path
    elapsed_hours: float
    timestamp_iso: str = ""
    condition: str = "control"
    depth_path: Path | None = None
    mask_path: Path | None = None


def parse_timestamp_to_hours(value: str | float | int, reference_dt: datetime | None = None) -> tuple[float, datetime | None]:
    """ISO-8601, dosya adı zaman damgası veya sayısal saat değerini float saate çevirir."""
    if isinstance(value, (int, float)):
        val = float(value)
        if not np.isfinite(val):
            raise CorruptInputError(f"Geçersiz sayısal zaman damgası: {value}")
        return val, reference_dt

    text = str(value).strip()
    if not text:
        raise CorruptInputError("Boş zaman damgası ayrıştırılamadı.")

    # Sayısal saat ise
    try:
        num = float(text)
        if not np.isfinite(num):
            raise CorruptInputError(f"Sonlu olmayan zaman damgası: {text}")
        return num, reference_dt
    except ValueError:
        pass

    # Önce dosya adı zaman damgası desenini kontrol et (Python 3.11+ fromisoformat '08-15' ifadesini
    # saat dilimi ofseti (-15:00) olarak yanlış yorumlayabildiği için önce açık desen eşleştirilir)
    dt: datetime | None = None
    match = _FILENAME_TS_PATTERN.search(text)
    if ":" not in text and match:
        gd = match.groupdict()
        dt = datetime(
            int(gd["year"]),
            int(gd["month"]),
            int(gd["day"]),
            int(gd["hour"]),
            int(gd["minute"]),
            int(gd["second"] or 0),
        )
    else:
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
            dt = parsed.replace(tzinfo=None)
        except ValueError:
            if match:
                gd = match.groupdict()
                dt = datetime(
                    int(gd["year"]),
                    int(gd["month"]),
                    int(gd["day"]),
                    int(gd["hour"]),
                    int(gd["minute"]),
                    int(gd["second"] or 0),
                )

    if dt is None:
        raise CorruptInputError(f"Tanınmayan zaman damgası formatı: '{text}'")

    if reference_dt is None:
        return 0.0, dt
    delta_hours = (dt - reference_dt).total_seconds() / 3600.0
    return float(delta_hours), reference_dt


def safe_imread(path: Path, flags: int = cv2.IMREAD_COLOR) -> np.ndarray:
    """Unicode (Türkçe karakterli Windows/OneDrive yolları dahil) güvenli görüntü okuma (Q02)."""
    path = Path(path)
    if not path.exists() or not path.is_file():
        raise CorruptInputError(f"Görüntü dosyası bulunamadı: {path}")
    raw_bytes = np.fromfile(str(path), dtype=np.uint8)
    if raw_bytes.size == 0:
        raise CorruptInputError(f"Bozuk veya 0-bayt dosya: {path}")
    img = cv2.imdecode(raw_bytes, flags)
    if img is None or img.size == 0:
        raise CorruptInputError(f"Bozuk görüntü kodu çözülemedi: {path}")
    return img


def safe_imwrite(path: Path, img: np.ndarray) -> Path:
    """Unicode/OneDrive dosya yollarıyla tam uyumlu güvenli PNG/görüntü yazma."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    ext = path.suffix if path.suffix else ".png"
    ok, encoded = cv2.imencode(ext, img)
    if not ok:
        raise CorruptInputError(f"Görüntü kodlanamadı: {path}")
    encoded.tofile(str(path))
    return path


def write_standard_plant_sequence(
    plant_dir: Path,
    rgb_frames: list[np.ndarray],
    elapsed_hours: list[float],
    timestamps_iso: list[str] | None = None,
    depth_frames: list[np.ndarray | None] | None = None,
    mask_frames: list[np.ndarray | None] | None = None,
    condition: str = "control",
) -> Path:
    """Görüntü dizisini rapordaki standart şemaya (rgb_XXXX.png + timestamps.csv) yazar."""
    if len(rgb_frames) != len(elapsed_hours):
        raise ValueError("rgb_frames ve elapsed_hours uzunlukları eşit olmalıdır.")

    plant_dir = Path(plant_dir)
    plant_dir.mkdir(parents=True, exist_ok=True)
    # Yeniden dönüştürmelerde önceki koşudan kalan yetim (stale) kare/maske/derinlik dosyalarını temizle
    for pattern in ("rgb_*.png", "depth_*.png", "mask_*.png"):
        for stale_file in plant_dir.glob(pattern):
            stale_file.unlink(missing_ok=True)
    csv_path = plant_dir / "timestamps.csv"

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["frame_id", "timestamp_iso", "elapsed_hours", "condition"])
        for idx, (rgb, hrs) in enumerate(zip(rgb_frames, elapsed_hours)):
            fid = f"{idx:04d}"
            safe_imwrite(plant_dir / f"rgb_{fid}.png", rgb)
            if depth_frames is not None and depth_frames[idx] is not None:
                depth_arr = depth_frames[idx]
                assert depth_arr is not None
                safe_imwrite(plant_dir / f"depth_{fid}.png", depth_arr.astype(np.uint16))
            if mask_frames is not None and mask_frames[idx] is not None:
                mask_arr = mask_frames[idx]
                assert mask_arr is not None
                safe_imwrite(plant_dir / f"mask_{fid}.png", mask_arr.astype(np.uint8))

            ts_str = timestamps_iso[idx] if timestamps_iso else f"t+{hrs:.2f}h"
            writer.writerow([fid, ts_str, f"{hrs:.6f}", condition])

    return plant_dir


class PlantSequenceLoader:
    """Standart şemadaki bir bitki dizisini zamana göre sıralı okuyan yükleyici."""

    def __init__(
        self,
        plant_dir: Path,
        dataset_name: str = "aberystwyth",
        expected_period_hours: float = 0.25,
        modality: Modality = "RGB",
    ) -> None:
        self.plant_dir = Path(plant_dir)
        self.plant_id = self.plant_dir.name
        self.dataset_name = dataset_name
        self.expected_period_hours = expected_period_hours
        self.modality: Modality = modality
        self.records: list[FrameRecord] = self._load_records()

    def _load_records(self) -> list[FrameRecord]:
        if not self.plant_dir.exists():
            raise CorruptInputError(f"Bitki klasörü bulunamadı: {self.plant_dir}")
        csv_path = self.plant_dir / "timestamps.csv"
        if not csv_path.exists():
            raise CorruptInputError(f"timestamps.csv eksik: {csv_path}")

        records: list[FrameRecord] = []
        ref_dt: datetime | None = None
        with csv_path.open("r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames or "frame_id" not in reader.fieldnames:
                raise CorruptInputError(f"Geçersiz timestamps.csv başlığı: {csv_path}")

            for row in reader:
                fid = str(row["frame_id"]).strip()
                raw_hours = row.get("elapsed_hours", "").strip()
                raw_iso = row.get("timestamp_iso", "").strip()
                if raw_hours:
                    hrs, _ = parse_timestamp_to_hours(raw_hours)
                else:
                    hrs, ref_dt = parse_timestamp_to_hours(raw_iso, ref_dt)

                rgb_path = self.plant_dir / f"rgb_{fid}.png"
                depth_path = self.plant_dir / f"depth_{fid}.png"
                mask_path = self.plant_dir / f"mask_{fid}.png"
                records.append(
                    FrameRecord(
                        frame_id=fid,
                        rgb_path=rgb_path,
                        elapsed_hours=hrs,
                        timestamp_iso=raw_iso,
                        condition=row.get("condition", "control").strip() or "control",
                        depth_path=depth_path if depth_path.exists() else None,
                        mask_path=mask_path if mask_path.exists() else None,
                    )
                )

        if not records:
            raise CorruptInputError(f"timestamps.csv içinde hiç kayıt yok: {csv_path}")

        # Karışık dosya sırasına karşı zamana göre deterministik sıralama (Bölüm 5.3 Sistem Testi)
        records.sort(key=lambda r: (r.elapsed_hours, r.frame_id))
        return records

    def _read_single(self, rec: FrameRecord) -> tuple[np.ndarray, np.ndarray | None, np.ndarray | None]:
        read_flag = cv2.IMREAD_GRAYSCALE if self.modality == "NIR" else cv2.IMREAD_COLOR
        img = safe_imread(rec.rgb_path, flags=read_flag)
        if self.modality != "NIR" and img.ndim == 3:
            img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

        depth = None
        if rec.depth_path is not None:
            depth = safe_imread(rec.depth_path, flags=cv2.IMREAD_UNCHANGED).astype(np.float32)

        mask = None
        if rec.mask_path is not None:
            raw_m = safe_imread(rec.mask_path, flags=cv2.IMREAD_GRAYSCALE)
            mask = (raw_m > 0).astype(np.uint8)

        return img, depth, mask

    def iter_pairs(self, step: int = 1) -> Iterator[RawFramePair]:
        """Ardışık (t, t+k) kare çiftlerini üretir (ADR-02 adaptif adım k desteğiyle)."""
        if step < 1:
            raise ValueError("Adım (step) >= 1 olmalıdır.")
        for i in range(len(self.records) - step):
            r0, r1 = self.records[i], self.records[i + step]
            img0, dep0, msk0 = self._read_single(r0)
            img1, dep1, msk1 = self._read_single(r1)
            yield RawFramePair(
                dataset_name=self.dataset_name,
                plant_id=self.plant_id,
                img_t=img0,
                img_t1=img1,
                timestamp_t_hours=r0.elapsed_hours,
                timestamp_t1_hours=r1.elapsed_hours,
                expected_period_hours=self.expected_period_hours * step,
                modality=self.modality,
                depth_t=dep0,
                depth_t1=dep1,
                gt_mask_t=msk0,
                gt_mask_t1=msk1,
                frame_id_t=r0.frame_id,
                frame_id_t1=r1.frame_id,
            )

    def iter_isophase_pairs(
        self,
        target_hours: float = 24.0,
        tolerance_hours: float = 0.5,
    ) -> Iterator[RawFramePair]:
        """Gece boşluklu serilerde (Aberystwyth) doğrudan 24-saat eş-faz (It -> It+24sa) çiftleri üretir (ADR-03)."""
        times = np.array([r.elapsed_hours for r in self.records], dtype=np.float64)
        for i, r0 in enumerate(self.records):
            diffs = np.abs((times - r0.elapsed_hours) - target_hours)
            j = int(np.argmin(diffs))
            if j > i and diffs[j] <= tolerance_hours:
                r1 = self.records[j]
                img0, dep0, msk0 = self._read_single(r0)
                img1, dep1, msk1 = self._read_single(r1)
                yield RawFramePair(
                    dataset_name=self.dataset_name,
                    plant_id=self.plant_id,
                    img_t=img0,
                    img_t1=img1,
                    timestamp_t_hours=r0.elapsed_hours,
                    timestamp_t1_hours=r1.elapsed_hours,
                    expected_period_hours=target_hours,
                    modality=self.modality,
                    depth_t=dep0,
                    depth_t1=dep1,
                    gt_mask_t=msk0,
                    gt_mask_t1=msk1,
                    frame_id_t=r0.frame_id,
                    frame_id_t1=r1.frame_id,
                )

    def iter_multistride_window(
        self,
        anchor_idx: int,
        strides: tuple[int, ...] = (1, 4, 8),
    ) -> dict[int, RawFramePair]:
        """R02 B-Planı (Temporal Stride Stacking): Sabit t anından (t+1, t+4, t+8) çiftlerini birlikte üretir."""
        if anchor_idx < 0 or anchor_idx >= len(self.records):
            raise IndexError(f"anchor_idx sınır dışı: {anchor_idx}")
        r0 = self.records[anchor_idx]
        img0, dep0, msk0 = self._read_single(r0)
        out: dict[int, RawFramePair] = {}
        for k in strides:
            if k >= 1 and (anchor_idx + k) < len(self.records):
                rk = self.records[anchor_idx + k]
                imgk, depk, mskk = self._read_single(rk)
                out[int(k)] = RawFramePair(
                    dataset_name=self.dataset_name,
                    plant_id=self.plant_id,
                    img_t=img0,
                    img_t1=imgk,
                    timestamp_t_hours=r0.elapsed_hours,
                    timestamp_t1_hours=rk.elapsed_hours,
                    expected_period_hours=self.expected_period_hours * k,
                    modality=self.modality,
                    depth_t=dep0,
                    depth_t1=depk,
                    gt_mask_t=msk0,
                    gt_mask_t1=mskk,
                    frame_id_t=r0.frame_id,
                    frame_id_t1=rk.frame_id,
                )
        return out
