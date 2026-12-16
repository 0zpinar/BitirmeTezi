"""M03 yumuşatma deneyi: gerçek optik akış gürültüsü ve Gauss yumuşatmanın etkisi.

Ne yapar?
    1. Ahmed Taha'nın simülatörüyle dokulu bir yaprak görüntüsünü bilgisayarda tam %2,5 büyütür.
       Doğru cevap bilinir: gerçek diverjans = 2 x 0,025 = 0,05.
    2. Okları elle yazmaz, Farnebäck optik akışına BULDURUR (M02'nin yapacağı iş).
    3. Bulunan oklardan diverjansı farklı yumuşatma (sigma) seviyeleriyle hesaplar
       ve gerçek değerle karşılaştırır. Renkli haritaları outputs/ klasörüne kaydeder.

Çalıştırma:  .\\.venv\\Scripts\\python.exe scripts\\m03_yumusatma_deneyi.py
Rapor karşılığı: Bölüm 3.1 (türevden önce yumuşatma), ADR-04, F03, Bölüm 5.2 (Verification)
Sorumlu: Sinan Kabak
"""

from __future__ import annotations

from pathlib import Path
import sys

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from m01.schema import safe_imwrite  # noqa: E402
from m03.kinematics import compute_divergence  # noqa: E402
from verification.synthetic_simulator import (  # noqa: E402
    SyntheticWarpParams,
    create_synthetic_rosette_base,
    generate_synthetic_pair,
)

SIGMALAR = [0, 1, 2, 4, 8]   # 0 = yumuşatma yok


def farneback_akisi(img_t: np.ndarray, img_t1: np.ndarray) -> np.ndarray:
    """İki RGB görüntü arasındaki ok haritasını (HxWx2, piksel) Farnebäck ile bulur."""
    g0 = cv2.cvtColor(img_t, cv2.COLOR_RGB2GRAY)
    g1 = cv2.cvtColor(img_t1, cv2.COLOR_RGB2GRAY)
    return cv2.calcOpticalFlowFarneback(g0, g1, None, 0.5, 4, 21, 5, 7, 1.5,
                                        cv2.OPTFLOW_FARNEBACK_GAUSSIAN)



def renkli_harita(div: np.ndarray, mask: np.ndarray, baslik: str) -> np.ndarray:
    """Diverjansı renge çevirir: koyu mavi = 0 veya küçülme, yeşil ≈ 0,05 (doğru değer), kırmızı ≥ 0,10."""
    olcek = np.clip(div / 0.10, 0.0, 1.0)
    renkli = cv2.applyColorMap((olcek * 255).astype(np.uint8), cv2.COLORMAP_JET)
    renkli[mask == 0] = (40, 40, 40)                       # yaprak dışı: koyu gri
    cv2.putText(renkli, baslik, (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    return renkli


def main() -> None:
    img, mask = create_synthetic_rosette_base()
    params = SyntheticWarpParams(alpha=0.025)              # %2,5 doğrusal büyüme
    ornek = generate_synthetic_pair(img, mask, params)
    gercek = params.theoretical_divergence_2d              # = 0,05

    flow = farneback_akisi(ornek.img_t, ornek.img_t1)
    ic_maske = cv2.erode(ornek.mask_t, np.ones((5, 5), np.uint8)) > 0   # yaprak kenarından 2 px içeri

    print(f"Gerçek diverjans: {gercek:.4f}   (yaprak içi piksel sayısı: {int(ic_maske.sum())})\n")
    print(f"{'sigma':>5} | {'ortalama':>8} | {'hata %':>6} | {'piksel gürültüsü (std)':>22}")
    print("-" * 52)

    paneller = []
    for sigma in SIGMALAR:
        div = compute_divergence(flow, sigma=sigma)   # yumuşatma artık M03 fonksiyonunun içinde
        degerler = div[ic_maske]
        ortalama = float(degerler.mean())
        hata = abs(ortalama - gercek) / gercek * 100
        print(f"{sigma:>5} | {ortalama:>8.4f} | {hata:>6.1f} | {float(degerler.std()):>22.4f}")
        if sigma in (0, 2, 8):
            paneller.append(renkli_harita(div, ic_maske, f"sigma = {sigma}"))

    cikti = PROJECT_ROOT / "outputs" / "m03_yumusatma.png"
    safe_imwrite(cikti, np.hstack(paneller))
    print(f"\nHaritalar kaydedildi: {cikti}")


if __name__ == "__main__":
    main()