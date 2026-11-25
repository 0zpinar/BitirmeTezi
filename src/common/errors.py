"""Proje genelinde paylaşılan hata kodları ve istisna sınıfları (Bölüm 4.1 & Q02)."""

from __future__ import annotations

# Rapor Bölüm 4.1 Hata ve Uyarı Kodları
ERR_INVALID_FRAME = "ERR_INVALID_FRAME"
ERR_CORRUPT_INPUT = "ERR_CORRUPT_INPUT"
ERR_RESOLUTION_MISMATCH = "ERR_RESOLUTION_MISMATCH"
ERR_DATA_LEAKAGE = "ERR_DATA_LEAKAGE"
WARN_LOW_CONFIDENCE = "WARN_LOW_CONFIDENCE"


class PlantKinematicsError(Exception):
    """Tüm modül hataları için taban sınıf (sessiz hata aktarımını engeller)."""

    def __init__(self, code: str, message: str, details: dict | None = None) -> None:
        self.code = code
        self.message = message
        self.details = details or {}
        super().__init__(f"[{code}] {message}")


class InvalidFrameError(PlantKinematicsError):
    """M01 tarafından geçersiz/gece/bozuk kare veya periyot aşımında fırlatılır."""

    def __init__(self, message: str, details: dict | None = None) -> None:
        super().__init__(ERR_INVALID_FRAME, message, details)


class CorruptInputError(PlantKinematicsError):
    """Bozuk dosya, okunamayan görüntü veya NaN/Inf giriş durumunda fırlatılır (Q02)."""

    def __init__(self, message: str, details: dict | None = None) -> None:
        super().__init__(ERR_CORRUPT_INPUT, message, details)


class DataLeakageError(PlantKinematicsError):
    """Aynı fiziksel bitkinin (plant_id) birden fazla kümeye sızması halinde fırlatılır."""

    def __init__(self, message: str, details: dict | None = None) -> None:
        super().__init__(ERR_DATA_LEAKAGE, message, details)
