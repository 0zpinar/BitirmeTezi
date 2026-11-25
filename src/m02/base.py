"""M02: Elastik Optik Akış & 4B Sahne Akışı Motoru soyut arayüzü.

Sorumlu Ekip Üyesi: Ahmet Eren Aktaş
Çapraz Doğrulama Test Sorumlusu: Ahmed Taha Özpınar (T-VER-01)
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from common.contracts import FlowMethod, M01Output, M02Output


class OpticalFlowEngineBase(ABC):
    """M02 modülü için tüm akış algoritmalarının (Farnebäck, TV-L1, RAFT) uyacağı sözleşme."""

    method_name: FlowMethod

    @abstractmethod
    def compute_flow(self, preprocessed: M01Output) -> M02Output:
        """Normalize edilmiş kare çifti ve ROI maskesinden 2B/4B hız ve güven alanı üretir."""
        raise NotImplementedError
