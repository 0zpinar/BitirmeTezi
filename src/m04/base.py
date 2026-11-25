"""M04: Masaüstü Analiz Arayüzü (PC GUI) & Doğrulama/Raporlama Hattı soyut arayüzü.

Sorumlu Ekip Üyesi: Sinan Kabak
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class ExperimentReporterBase(ABC):
    """Tekrarlanabilir CSV/JSON deney raporu üreteci taban sınıfı (F05)."""

    @abstractmethod
    def export_report(self, metrics: dict[str, Any], output_dir: Path) -> Path:
        """Deney metriklerini sabit şemalı JSON/CSV olarak dışa aktarır."""
        raise NotImplementedError
