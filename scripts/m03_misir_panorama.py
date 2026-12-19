r"""M03 Hafta 6: Mısır taramasının 28 durağından tüm sırayı gösteren tek bir panorama yapar.

Neden: Kamera her durakta ray üzerinde ~45 piksel yana kayıyor (m03_misir_duraklar.py ile ölçüldü).
Tek bir kare 4 bitkinin hepsini göstermiyor. Her durağın karesinden ortadaki dar bir şeridi kesip yan yana
koyarsak, tüm bitki sırasını soldan sağa gösteren tek bir resim elde ederiz ("şerit panorama").
Böylece 1-2-3-4 numaralı bitkiler tek resimde ayırt edilir ve günler alt alta konup büyüme karşılaştırılır.

Önce `m03_misir_ornekle.py ... --adim 40` ile her günün durak karelerinin indirilmiş olması gerekir.
Rapor karşılığı: Bölüm 2.2 (veri hazırlığı), F04, Bölüm 8.2 Hafta 6–7. Sorumlu: Sinan Kabak

Çalıştırma:
    .\.venv\Scripts\python.exe scripts\m03_misir_panorama.py --gunler 2020-10-14 2020-10-20
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
from m03_misir_duraklar import duraklari_oku, kare_oku, kayma_olc  # noqa: E402  (kendi betiğimiz)


def renkli_duraklar(gun_klasoru: Path, siralar: list[int]) -> dict[int, np.ndarray]:
    """Gri okunmuş durakların renkli hallerini yükler (panorama renkli olsun diye)."""
    yollar = {}
    for s in siralar:
        aday = sorted(gun_klasoru.glob(f"pic_*_{s:06d}.jpg"))
        if aday:
            yollar[s] = aday[-1] if len(aday) == 1 else max(aday, key=lambda p: p.stat().st_size)
    return {s: kare_oku(p, cv2.IMREAD_COLOR) for s, p in yollar.items()}


def serit_panorama(kareler: dict[int, np.ndarray], griler: dict[int, np.ndarray]) -> tuple[np.ndarray, dict[int, int]]:
    """Ardışık durakların kaymasını ölçer, her kareden ortadaki şeridi kesip yan yana dizer.

    Döndürür: panorama görüntüsü ve her durağın panoramadaki orta noktası (x).
    """
    siralar = sorted(kareler)
    h, w = kareler[siralar[0]].shape[:2]
    # 1) Ardışık kaymalar. Kamera sağa gidince içerik sola kayar -> dx negatif (ölçümümüzde böyle çıktı).
    #    Kamera ters yöne gidiyorsa (dx pozitif) durakları ters sırada dizeriz ki panorama soldan sağa olsun.
    isaretli = [kayma_olc(griler[a], griler[b])[0] for a, b in zip(siralar, siralar[1:])]
    if np.mean(isaretli) > 0:
        siralar = siralar[::-1]
        isaretli = [-d for d in isaretli[::-1]]
    adimlar = [abs(d) for d in isaretli]
    # 2) Her durağın panoramadaki sol kenarı = önceki adımların toplamı
    konumlar = [0] + list(np.cumsum(adimlar).round().astype(int))
    tuval = np.zeros((h, konumlar[-1] + w, 3), np.uint8)
    merkez = w // 2
    # Şerit sınırları panorama koordinatında: iki komşu durağın orta noktalarının tam ortası.
    # Böylece şeritler arasında boşluk (siyah çizgi) ya da üst üste binme kalmaz.
    ortalar = [k + merkez for k in konumlar]
    sinirlar = [0] + [(a + b) // 2 for a, b in zip(ortalar, ortalar[1:])] + [konumlar[-1] + w]
    for i, s in enumerate(siralar):
        p0, p1 = sinirlar[i], sinirlar[i + 1]          # panoramadaki şerit
        x0, x1 = p0 - konumlar[i], p1 - konumlar[i]    # aynı şerit, bu durağın karesinde
        tuval[:, p0:p1] = kareler[s][:, x0:x1]
    orta_noktalar = {s: k + merkez for s, k in zip(siralar, konumlar)}
    return tuval, orta_noktalar


def etiketle(pano: np.ndarray, baslik: str, orta_noktalar: dict[int, int]) -> np.ndarray:
    pano = pano.copy()
    for s, x in orta_noktalar.items():
        if s % 200 == 0:  # her 5 durakta bir numara yaz
            cv2.line(pano, (x, pano.shape[0] - 30), (x, pano.shape[0]), (255, 255, 255), 2)
            cv2.putText(pano, f"#{s}", (x + 4, pano.shape[0] - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
    ust = np.full((50, pano.shape[1], 3), 255, np.uint8)
    cv2.putText(ust, baslik, (10, 36), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 0), 2, cv2.LINE_AA)
    return np.vstack([ust, pano])


def main() -> int:
    ap = argparse.ArgumentParser(description="Mısır taramasından şerit panorama yapar.")
    ap.add_argument("--gunler", nargs="+", required=True)
    ap.add_argument("--deneme", type=int, default=1)
    ap.add_argument("--aralik", type=int, default=40,
                    help="Kameranın dikey tarama döngüsü (kare). Deneme 1: 40, Deneme 3: 29")
    ap.add_argument("--genislik", type=int, default=2400, help="Karşılaştırma resminin genişliği (piksel)")
    args = ap.parse_args()

    ham = PROJECT_ROOT / "data" / "raw" / "misir" / f"trial{args.deneme:03d}"
    cikti = PROJECT_ROOT / "outputs" / "misir"
    cikti.mkdir(parents=True, exist_ok=True)

    satirlar = []
    for gun in args.gunler:
        griler = duraklari_oku(ham / gun, aralik=args.aralik)
        if len(griler) < 2:
            print(f"[UYARI] {gun}: durak kareleri yok (önce --adim 40 ile indir).")
            continue
        renkliler = renkli_duraklar(ham / gun, sorted(griler))
        pano, orta = serit_panorama(renkliler, griler)
        pano = etiketle(pano, f"{gun}", orta)
        yol = cikti / f"panorama_{gun}.jpg"
        cv2.imwrite(str(yol), pano, [cv2.IMWRITE_JPEG_QUALITY, 90])
        print(f"[TAMAM] {gun}: panorama {pano.shape[1]}x{pano.shape[0]} px -> {yol}")
        satirlar.append(pano)

    if len(satirlar) >= 2:
        # Günleri alt alta, aynı genişliğe ölçekleyerek koy
        olcekli = [cv2.resize(p, (args.genislik, int(p.shape[0] * args.genislik / p.shape[1])), interpolation=cv2.INTER_AREA) for p in satirlar]
        yol = cikti / f"panorama_karsilastirma_trial{args.deneme:03d}.jpg"
        cv2.imwrite(str(yol), np.vstack(olcekli), [cv2.IMWRITE_JPEG_QUALITY, 88])
        print(f"[TAMAM] Günler alt alta: {yol}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
