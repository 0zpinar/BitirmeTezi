r"""M03 Hafta 6: Mısır setinde her bitkinin günlük yaprak alanını ve "canlılık" renk ölçüsünü çıkarır.

Ne ölçüyoruz (basitçe):
  1) Yaprak alanı: Panoramada bitkiye ait piksel sayısı. Bitki büyüdükçe artar. Bu, raporun "yeşil alan sayımı"
     dediği en basit büyüme referansı.
  2) Canlılık renk ölçüsü (renk ölçümü referansı): Kamera NGB; kırmızı kanalın yerinde YAKIN KIZILÖTESİ (NIR)
     var. Sağlıklı yaprak NIR'ı çok güçlü yansıtır, maviyi soğurur. Bu yüzden
         canlılık = (NIR - Mavi) / (NIR + Mavi)
     yaprakta yüksek, beyaz/pembe arka planda düşüktür. Yaprak strese girip sararınca/solunca NIR yansıması
     düşer, mavi artar -> canlılık düşer. Normal kamerada ExG (2G-R-B) neyse, NGB kamerada bu odur.
     (Literatürde "NGB/mavi tabanlı NDVI" diye geçer.)

Nasıl:
  - Her gün için panorama (m03_misir_panorama.py ile aynı yöntem) bellekte kurulur.
  - Canlılık haritası eşiklenerek (Otsu) bitki maskesi çıkarılır.
  - Alt bölgedeki gövde sütunlarından 4 bitkinin yeri bulunur; panorama gövdeler arası orta çizgilerden 4'e bölünür.
  - Her bitki için alan ve ortalama canlılık CSV'ye yazılır, grafik çizilir.

Bilinen sınırlar (hata analizine): panorama ek yerlerinde paralaks; komşu bitkilerin yaprak uçları sınırı
geçebilir; kadrajdan taşan bitkinin tepesi sayılamaz; akşam oturumlarında (18 ve 25 Ekim) ışık farklı.

Rapor karşılığı: F04 (renk referansı), Bölüm 5.2 Geçerleme, Bölüm 8.2 Hafta 6–7. Sorumlu: Sinan Kabak

Çalıştırma:
    .\.venv\Scripts\python.exe scripts\m03_misir_olcum.py --gunler 2020-10-14 2020-10-15 ... 2020-10-23
"""

from __future__ import annotations

import argparse
import csv
import sys
from datetime import date
from pathlib import Path

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
from m03_misir_duraklar import duraklari_oku  # noqa: E402
from m03_misir_panorama import renkli_duraklar, serit_panorama  # noqa: E402

# Veri seti sayfası: soldan 1 ve 3 sulanan, 2 ve 4 susuz (kameranın gördüğü soldan sağa varsayıldı)
DURUMLAR = {1: "sulanan", 2: "susuz", 3: "sulanan", 4: "susuz"}


def canlilik_haritasi(bgr: np.ndarray) -> np.ndarray:
    """NGB görüntüde (OpenCV sırası B, G, R=NIR) canlılık = (NIR - Mavi) / (NIR + Mavi), -1..1 arası."""
    b = bgr[:, :, 0].astype(np.float32)
    nir = bgr[:, :, 2].astype(np.float32)
    return (nir - b) / (nir + b + 1e-6)


def bitki_maskesi(canlilik: np.ndarray, ust_kesim: float = 0.12) -> tuple[np.ndarray, float]:
    """Otsu ile eşik bulur; üstteki lamba rafı bölgesini (ilk %12) dışarıda bırakır."""
    olcekli = np.clip((canlilik + 1) * 127.5, 0, 255).astype(np.uint8)
    esik, maske = cv2.threshold(olcekli, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    maske = maske > 0
    maske[: int(maske.shape[0] * ust_kesim)] = False
    # Küçük gürültü noktalarını temizle (ince kabloların bir kısmı da gider)
    maske = cv2.morphologyEx(maske.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
    return maske, esik / 127.5 - 1


def govde_konumlari(maske: np.ndarray, bitki_sayisi: int = 4) -> list[int]:
    """Görüntünün alt bölgesinde (saksıların hemen üstü) en çok bitki pikseli olan sütunlar = gövdeler."""
    h, w = maske.shape
    bant = maske[int(h * 0.60) : int(h * 0.85)]
    profil = cv2.GaussianBlur(bant.sum(axis=0).astype(np.float32).reshape(1, -1), (0, 0), sigmaX=w / 200).ravel()
    min_aralik = w // (bitki_sayisi * 2)
    tepeler: list[int] = []
    for x in np.argsort(profil)[::-1]:
        if all(abs(int(x) - t) >= min_aralik for t in tepeler):
            tepeler.append(int(x))
        if len(tepeler) == bitki_sayisi:
            break
    return sorted(tepeler)


def main() -> int:
    ap = argparse.ArgumentParser(description="Mısır bitkilerinin günlük alanını ve canlılık ölçüsünü çıkarır.")
    ap.add_argument("--gunler", nargs="+", required=True)
    ap.add_argument("--deneme", type=int, default=1)
    ap.add_argument("--aralik", type=int, default=40,
                    help="Kameranın dikey tarama döngüsü (kare). Deneme 1: 40, Deneme 3: 29")
    args = ap.parse_args()

    ham = PROJECT_ROOT / "data" / "raw" / "misir" / f"trial{args.deneme:03d}"
    cikti = PROJECT_ROOT / "outputs" / "misir"
    cikti.mkdir(parents=True, exist_ok=True)
    ilk_gun = date.fromisoformat(min(args.gunler))
    satirlar = []

    for gun in args.gunler:
        griler = duraklari_oku(ham / gun, aralik=args.aralik)
        if len(griler) < 2:
            print(f"[UYARI] {gun}: durak kareleri yok, atlanıyor.")
            continue
        pano, _ = serit_panorama(renkli_duraklar(ham / gun, sorted(griler)), griler)
        can = canlilik_haritasi(pano)
        maske, esik = bitki_maskesi(can)
        govdeler = govde_konumlari(maske)
        sinirlar = [0] + [(a + b) // 2 for a, b in zip(govdeler, govdeler[1:])] + [maske.shape[1]]

        # Kontrol görseli: maske yeşil, bitki sınırları beyaz çizgi, gövdeler sarı
        kontrol = pano.copy()
        kontrol[maske] = (0.5 * kontrol[maske] + 0.5 * np.array([0, 255, 0])).astype(np.uint8)
        gun_no = (date.fromisoformat(gun) - ilk_gun).days
        for i in range(4):
            x0, x1 = sinirlar[i], sinirlar[i + 1]
            m = maske[:, x0:x1]
            alan = int(m.sum())
            ort_can = float(can[:, x0:x1][m].mean()) if alan else float("nan")
            satirlar.append({"gun": gun, "gun_no": gun_no, "bitki": i + 1, "durum": DURUMLAR[i + 1],
                             "alan_px": alan, "canlilik": round(ort_can, 4), "otsu_esik": round(esik, 3)})
            cv2.line(kontrol, (x1, 0), (x1, kontrol.shape[0]), (255, 255, 255), 3)
            cv2.line(kontrol, (govdeler[i], int(kontrol.shape[0] * 0.6)), (govdeler[i], int(kontrol.shape[0] * 0.85)), (0, 255, 255), 5)
            cv2.putText(kontrol, f"{i + 1} {DURUMLAR[i + 1]}", (x0 + 15, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (255, 255, 255), 4)
        cv2.imwrite(str(cikti / f"olcum_maske_{gun}.jpg"), cv2.resize(kontrol, None, fx=0.5, fy=0.5))
        print(f"{gun}: gövdeler x={govdeler}  alanlar={[r['alan_px'] for r in satirlar[-4:]]}  "
              f"canlılık={[r['canlilik'] for r in satirlar[-4:]]}")

    csv_yolu = cikti / f"olcum_bitki_gunluk_trial{args.deneme:03d}.csv"
    with open(csv_yolu, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(satirlar[0]))
        w.writeheader()
        w.writerows(satirlar)
    print(f"\n[TAMAM] Tablo: {csv_yolu}")

    # Grafik: alan (ilk güne göre oran) ve canlılık, 4 bitki
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.8))
    for b in range(1, 5):
        rs = [r for r in satirlar if r["bitki"] == b]
        gunler = [r["gun_no"] for r in rs]
        ilk_alan = rs[0]["alan_px"] or 1
        stil = dict(color="#2a7ab9" if DURUMLAR[b] == "sulanan" else "#d9822b",
                    linestyle="-" if DURUMLAR[b] == "sulanan" else "--", marker="o" if b in (1, 2) else "s")
        ax1.plot(gunler, [r["alan_px"] / ilk_alan for r in rs], label=f"Bitki {b} ({DURUMLAR[b]})", **stil)
        ax2.plot(gunler, [r["canlilik"] for r in rs], label=f"Bitki {b} ({DURUMLAR[b]})", **stil)
    ax1.set(title="Yaprak alanı (ilk güne göre kat)", xlabel=f"Gün ({ilk_gun} = 0)", ylabel="Alan / ilk gün alanı")
    ax2.set(title="Canlılık = (NIR − Mavi) / (NIR + Mavi)", xlabel=f"Gün ({ilk_gun} = 0)", ylabel="Ortalama canlılık")
    for ax in (ax1, ax2):
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
    fig.suptitle(f"NC State mısır kuraklık seti – Deneme {args.deneme} (her gün bir tam tarama)")
    fig.tight_layout()
    grafik = cikti / f"olcum_grafik_trial{args.deneme:03d}.png"
    fig.savefig(grafik, dpi=130)
    print(f"[TAMAM] Grafik: {grafik}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
