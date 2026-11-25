"""Veri Sızıntısını Önleyen Ayrım (Plant-ID Disjoint Split — Rapor Bölüm 2.2 Adım 1).

İndirilen veri setlerindeki fiziksel bitkileri (plant_id) sabit rastgele tohumla
%60 Geliştirme (dev), %20 Doğrulama (val) ve %20 Nihai Test (test) olarak ayırır.
Aynı fiziksel bitkinin farklı saatlerdeki kareleri kesinlikle iki kümeye birden giremez.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Sequence

import numpy as np

from common.contracts import SplitName
from common.errors import DataLeakageError


@dataclass(slots=True)
class PlantSplitManifest:
    """Plant-ID ayrık bölme çıktısı ve doğrulama özeti."""

    dataset_name: str
    seed: int
    ratios: tuple[float, float, float]
    dev: list[str]
    val: list[str]
    test: list[str]

    @property
    def total_plants(self) -> int:
        return len(self.dev) + len(self.val) + len(self.test)

    def get_split_for_plant(self, plant_id: str) -> SplitName:
        if plant_id in self.dev:
            return "dev"
        if plant_id in self.val:
            return "val"
        if plant_id in self.test:
            return "test"
        raise KeyError(f"'{plant_id}' manifest içinde bulunamadı.")

    def verify_no_leakage(self) -> None:
        """Üç küme arasında kesişim (veri sızıntısı) veya kopya olmadığını doğrular."""
        s_dev, s_val, s_test = set(self.dev), set(self.val), set(self.test)
        if len(s_dev) != len(self.dev) or len(s_val) != len(self.val) or len(s_test) != len(self.test):
            raise DataLeakageError("Aynı küme içinde mükerrer plant_id tespit edildi.")

        leak_dv = s_dev & s_val
        leak_dt = s_dev & s_test
        leak_vt = s_val & s_test
        if leak_dv or leak_dt or leak_vt:
            raise DataLeakageError(
                "Kümeler arası Plant-ID veri sızıntısı tespit edildi!",
                details={
                    "dev_val_overlap": sorted(leak_dv),
                    "dev_test_overlap": sorted(leak_dt),
                    "val_test_overlap": sorted(leak_vt),
                },
            )


def _allocate_counts(n: int, ratios: tuple[float, float, float]) -> tuple[int, int, int]:
    """Toplam n bitkiyi oranlara en yakın tam sayılara yuvarlar (n >= 3 ise her kümeye en az 1)."""
    if n <= 0:
        raise ValueError("Bölünecek plant_id listesi boş olamaz.")
    raw = [n * r for r in ratios]
    counts = [int(np.floor(x)) for x in raw]
    remainder = n - sum(counts)
    frac_order = np.argsort([x - c for x, c in zip(raw, counts)])[::-1]
    for idx in frac_order[:remainder]:
        counts[int(idx)] += 1

    if n >= 3:
        for i in range(3):
            if counts[i] == 0:
                donor = int(np.argmax(counts))
                counts[donor] -= 1
                counts[i] += 1
    return counts[0], counts[1], counts[2]


def create_plant_id_split(
    plant_ids: Sequence[str],
    dataset_name: str = "default",
    ratios: tuple[float, float, float] = (0.60, 0.20, 0.20),
    seed: int = 42,
    strata: dict[str, str] | None = None,
) -> PlantSplitManifest:
    """Plant-ID listesini deterministik ve sızıntısız olarak %60/%20/%20 böler.

    Args:
        plant_ids: Tekil bitki/saksı kimlikleri listesi.
        dataset_name: Veri seti adı (ör. 'aberystwyth', 'komatsuna', 'oppd').
        ratios: (dev, val, test) oranları; toplamı 1.0 olmalıdır.
        seed: Tekrarlanabilirlik için sabit rastgele tohum.
        strata: Opsiyonel katman etiketi (ör. {'plant_01': 'drought', 'plant_02': 'ideal'}).
    """
    if not np.isclose(sum(ratios), 1.0, atol=1e-6) or any(r < 0 for r in ratios):
        raise ValueError(f"Bölme oranları toplamı 1.0 olmalıdır, verilen: {ratios}")

    unique_ids = sorted(set(str(pid).strip() for pid in plant_ids if str(pid).strip()))
    if not unique_ids:
        raise ValueError("Geçerli hiçbir plant_id bulunamadı.")

    rng = np.random.default_rng(seed)
    dev_list: list[str] = []
    val_list: list[str] = []
    test_list: list[str] = []

    if strata:
        groups: dict[str, list[str]] = {}
        for pid in unique_ids:
            label = strata.get(pid, "default")
            groups.setdefault(label, []).append(pid)
        for label in sorted(groups.keys()):
            grp = list(groups[label])
            rng.shuffle(grp)
            n_dev, n_val, _ = _allocate_counts(len(grp), ratios)
            dev_list.extend(grp[:n_dev])
            val_list.extend(grp[n_dev : n_dev + n_val])
            test_list.extend(grp[n_dev + n_val :])
    else:
        shuffled = list(unique_ids)
        rng.shuffle(shuffled)
        n_dev, n_val, _ = _allocate_counts(len(shuffled), ratios)
        dev_list = shuffled[:n_dev]
        val_list = shuffled[n_dev : n_dev + n_val]
        test_list = shuffled[n_dev + n_val :]

    manifest = PlantSplitManifest(
        dataset_name=dataset_name,
        seed=seed,
        ratios=ratios,
        dev=sorted(dev_list),
        val=sorted(val_list),
        test=sorted(test_list),
    )
    manifest.verify_no_leakage()
    return manifest


def save_split_manifest(manifest: PlantSplitManifest, output_path: Path) -> Path:
    """Bölme manifestosunu tekrarlanabilir JSON formatında diske yazar."""
    manifest.verify_no_leakage()
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = asdict(manifest)
    payload["ratios"] = list(manifest.ratios)
    payload["counts"] = {
        "total": manifest.total_plants,
        "dev": len(manifest.dev),
        "val": len(manifest.val),
        "test": len(manifest.test),
    }
    output_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return output_path


def load_split_manifest(manifest_path: Path) -> PlantSplitManifest:
    """Kaydedilmiş JSON manifestosunu yükler ve sızıntı kontrolünden geçirir."""
    raw = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    manifest = PlantSplitManifest(
        dataset_name=raw["dataset_name"],
        seed=int(raw["seed"]),
        ratios=tuple(raw["ratios"]),  # type: ignore[arg-type]
        dev=list(raw["dev"]),
        val=list(raw["val"]),
        test=list(raw["test"]),
    )
    manifest.verify_no_leakage()
    return manifest
