"""M03: Kinematik Türev & Sirkadiyen Stres Analizörü soyut arayüzü.

Sorumlu Ekip Üyesi: Sinan Kabak
Çapraz Doğrulama Test Sorumlusu: Ahmet Eren Aktaş (T-VER-02 Green Teoremi)
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from common.contracts import M01Output, M02Output, M03Output


class KinematicAnalyzerBase(ABC):
    """Diverjans, Curl ve Sirkadiyen Stres skoru hesaplayıcı taban sınıfı."""

    @abstractmethod
    def analyze(self, m01_out: M01Output, m02_out: M02Output) -> M03Output:
        """Hız alanından diverjans, burkulma ve stres anomali skorunu üretir."""
        raise NotImplementedError
