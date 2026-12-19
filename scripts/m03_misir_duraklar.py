r"""M03 Hafta 6: Mısır taramasındaki 28 durağın kamera konumunu ölçer.

Neden: Kamera her 40 karede bir dikey tarama yapıyor (#0, #40, ... #1080 = 28 durak). Duraklar arasında
kamera ray üzerinde yana kayıyor mu, kayıyorsa nerede? Gözle küçük resimlerden anlamak zor. Bunun yerine
ardışık iki durağın karesini "faz korelasyonu" ile karşılaştırıyoruz: iki resim arasındaki kaymayı piksel
cinsinden veren bir yöntem (OpenCV `cv2.phaseCorrelate`). Kayma ~0 ise kamera yerinde durmuş, büyükse kaymış.

İkinci soru: Farklı günlerde aynı durak numarası aynı yeri mi gösteriyor? Bunun için iki günün aynı
durağını karşılaştırıyoruz; bitkiler büyüdüğü için yalnızca üstteki sabit bant (lamba rafı + duvar) kullanılır.

Önce `m03_misir_ornekle.py ... --adim 40` ile karelerin indirilmiş olması gerekir.
Rapor karşılığı: Bölüm 2.2 (ortak klasör yapısı / veri seçimi), F04, Bölüm 8.2 Hafta 6–7. Sorumlu: Sinan Kabak

Çalıştırma:
    .\.venv\Scripts\python.exe scripts\m03_misir_duraklar.py --gunler 2020-10-14 2020-10-20
"""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SIRA_DESENI = re.compile(r"_(\d{6})\.jpg$")
DURAK_ARALIGI = 40  # Deneme 1: kamera her 40 karede bir dikey taramayı yeniden başlatıyor (Deneme 3: 29)


def kare_oku(yol: Path, bayrak: int = cv2.IMREAD_COLOR) -> np.ndarray:
    """Resmi önce bayt olarak okuyup sonra çözer (m01.schema.safe_imread ile aynı yol, Q02).

    Neden: Windows'ta cv2.imread bazen "access violation" ile sessizce çöküyordu (15 Aralık, Deneme 3).
    """
    return cv2.imdecode(np.fromfile(str(yol), dtype=np.uint8), bayrak)


def duraklari_oku(gun_klasoru: Path, oturum_saati: str | None = None, aralik: int = DURAK_ARALIGI) -> dict[int, np.ndarray]:
    """Klasördeki #0, #40, #80 ... karelerini gri tonlamalı okur: {sira: görüntü}.

    Bir günde birden fazla oturum varsa (aynı sıra numarası iki kez), en çok karesi olan oturum seçilir.
    """
    oturumlar: dict[str, dict[int, Path]] = {}
    for yol in sorted(gun_klasoru.glob("pic_*.jpg")):
        m = SIRA_DESENI.search(yol.name)
        if not m:
            continue
        sira = int(m.group(1))
        if sira % aralik:
            continue
        oturum = yol.name.split("T")[1][:5]  # "10_39"
        oturumlar.setdefault(oturum, {})[sira] = yol
    if not oturumlar:
        return {}
    secilen = oturum_saati or max(oturumlar, key=lambda k: len(oturumlar[k]))
    return {s: kare_oku(p, cv2.IMREAD_GRAYSCALE) for s, p in sorted(oturumlar[secilen].items())}


def kayma_olc(a: np.ndarray, b: np.ndarray) -> tuple[float, float, float]:
    """İki gri görüntü arasındaki kaymayı (dx, dy) ve eşleşme gücünü (0–1) döndürür."""
    a = cv2.GaussianBlur(a.astype(np.float32), (5, 5), 0)
    b = cv2.GaussianBlur(b.astype(np.float32), (5, 5), 0)
    pencere = cv2.createHanningWindow(a.shape[::-1], cv2.CV_32F)  # kenar etkisini azaltır
    (dx, dy), guc = cv2.phaseCorrelate(a, b, pencere)
    return float(dx), float(dy), float(guc)


def main() -> int:
    ap = argparse.ArgumentParser(description="Mısır taramasındaki durakların kamera kaymasını ölçer.")
    ap.add_argument("--gunler", nargs="+", required=True)
    ap.add_argument("--deneme", type=int, default=1)
    ap.add_argument("--aralik", type=int, default=40,
                    help="Kameranın dikey tarama döngüsü (kare). Deneme 1: 40, Deneme 3: 29")
    ap.add_argument("--esik", type=float, default=15.0, help="Bu kadar pikselden büyük yatay kayma = kamera kaydı")
    args = ap.parse_args()

    ham = PROJECT_ROOT / "data" / "raw" / "misir" / f"trial{args.deneme:03d}"
    cikti = PROJECT_ROOT / "outputs" / "misir"
    cikti.mkdir(parents=True, exist_ok=True)
    gunluk: dict[str, dict[int, np.ndarray]] = {}

    # 1) Her gün içinde: ardışık duraklar arası kayma
    for gun in args.gunler:
        kareler = duraklari_oku(ham / gun, aralik=args.aralik)
        if len(kareler) < 2:
            print(f"[UYARI] {gun}: yeterli durak karesi yok (önce --adim 40 ile indir).")
            continue
        gunluk[gun] = kareler
        print(f"\n=== {gun}: ardışık duraklar arası kayma (piksel)")
        print("  durak   dx      dy     güç   yorum")
        grup, gruplar = [min(kareler)], []
        siralar = sorted(kareler)
        for onceki, simdiki in zip(siralar, siralar[1:]):
            dx, dy, guc = kayma_olc(kareler[onceki], kareler[simdiki])
            kaydi = abs(dx) > args.esik
            yorum = "KAMERA KAYDI" if kaydi else ""
            if guc < 0.05:
                yorum += " (zayıf eşleşme: kadraja biri girmiş olabilir)"
            print(f"  #{simdiki:<5} {dx:+7.1f} {dy:+6.1f}  {guc:.2f}  {yorum}")
            if kaydi:
                gruplar.append(grup)
                grup = []
            grup.append(simdiki)
        gruplar.append(grup)
        print(f"  -> {len(gruplar)} yatay konum bulundu:")
        for i, g in enumerate(gruplar, 1):
            print(f"     Konum {i}: #{g[0]} .. #{g[-1]} ({len(g)} durak)")

    # 2) Günler arası: aynı durak numarası aynı yeri mi gösteriyor? (sadece üst sabit bant)
    if len(gunluk) >= 2:
        ilk, *digerleri = list(gunluk)
        satirlar = []
        for diger in digerleri:
            print(f"\n=== {ilk} ile {diger}: aynı durak, üst bant karşılaştırması")
            print("  durak   dx      dy     güç")
            for sira in sorted(set(gunluk[ilk]) & set(gunluk[diger])):
                a, b = gunluk[ilk][sira], gunluk[diger][sira]
                h = min(a.shape[0], b.shape[0]) // 4  # üst %25: lamba rafı ve duvar, bitki yok
                dx, dy, guc = kayma_olc(a[:h], b[:h])
                print(f"  #{sira:<5} {dx:+7.1f} {dy:+6.1f}  {guc:.2f}")
                satirlar.append({"gun_a": ilk, "gun_b": diger, "durak": sira, "dx": round(dx, 1), "dy": round(dy, 1), "guc": round(guc, 3)})
        with open(cikti / "durak_gunler_arasi.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(satirlar[0]))
            w.writeheader()
            w.writerows(satirlar)
        print(f"\n[TAMAM] Günler arası tablo: {cikti / 'durak_gunler_arasi.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
