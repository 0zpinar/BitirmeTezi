r"""M03 Hafta 7: Mısır bitkilerini panoramadan değil, her bitkiyi en iyi gösteren TEK KAREDEN ölçer.

Neden (Deneme 3'te görülen sorunlar):
  - Panorama ek yerlerinde bitki parçalanabiliyor (21 Aralık'ta 3. bitki neredeyse kayboldu).
  - Saksı yanındaki turuncu lekeler bitki sanılıp sayıldı (21 Aralık, 2. bitki).
  - Bazı günlerde kamera taramaya farklı yerden başlıyor (20 Aralık): durak numarası aynı yeri göstermiyor.

Çözüm (basitçe):
  1) Kameranın o gün ne kadar kaydığını, günün birkaç karesini ilk günün (referans) bütün kareleriyle
     karşılaştırarak buluyoruz (en çok benzeyen kare). Sonra her bitkinin gövdesini o günkü yerine taşıyoruz.
     (Denenen ama yanıltan yollar: sadece üst bant — lamba rafları tekrar ediyor; sadece gövde eşleştirme —
     bitkiler arası mesafeler benzer olduğu için bitkiler karışabiliyor.)
  2) Her bitki için, gövdesini kadrajın ortasına en yakın gösteren tek kare seçiliyor (ek yeri yok).
  3) Maske: canlılık eşiği (Otsu). En üst (lambalar) ve en alt şerit (saksılar) dışarıda.
  4) Sadece gövdeye bağlı parçalar sayılıyor: gövdeye değmeyen lekeler (turuncu kareler, kablolar) atılıyor.
  5) Bitki o gün hiç çekilmemişse (20 Aralık'ta 1. bitki) ölçüm boş bırakılıyor (NaN), uydurulmuyor.

Çıktılar: outputs/misir/olcum_kare_bitki_gunluk_trialXXX.csv, olcum_kare_<gün>.jpg (kontrol), olcum_kare_grafik_trialXXX.png
Rapor karşılığı: F04, Bölüm 5.2 Geçerleme, Bölüm 6 hata analizi, Bölüm 8.2 Hafta 6–7. Sorumlu: Sinan Kabak

Çalıştırma:
    .\.venv\Scripts\python.exe scripts\m03_misir_olcum_kare.py --deneme 3 --aralik 29 --gunler 2020-12-17 ... 2020-12-22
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
from m03_misir_duraklar import duraklari_oku, kayma_olc  # noqa: E402
from m03_misir_olcum import DURUMLAR, bitki_maskesi, canlilik_haritasi, govde_konumlari  # noqa: E402
from m03_misir_panorama import renkli_duraklar, serit_panorama  # noqa: E402


def durak_farki(ref: dict, gun: dict) -> tuple[int, float]:
    """Kamera o gün taramaya farklı bir duraktan mı başladı? Kaç durak farkla?

    Günün 4 karesi, referans günün bütün kareleriyle karşılaştırılır (faz korelasyonu). Bitkiler birbirine
    benzediği için uzak bir kare de yüksek benzerlik verebilir; bu yüzden aynı numaralı durak çevresindeki
    eşleşme tercih edilir, uzak eşleşme ancak belirgin şekilde (1,5 kat) iyiyse kabul edilir.
    Dönüş: (durak farkı: referans_indeks - gün_indeks, ortalama eşleşme gücü)
    """
    ref_s = sorted(ref["kareler"])
    gun_s = sorted(gun["kareler"])
    ref_gri = [cv2.cvtColor(ref["kareler"][k], cv2.COLOR_BGR2GRAY) for k in ref_s]
    w = ref_gri[0].shape[1]
    farklar, gucler = [], []
    for q in (0.2, 0.4, 0.6, 0.8):
        j = int(len(gun_s) * q)
        g = cv2.cvtColor(gun["kareler"][gun_s[j]], cv2.COLOR_BGR2GRAY)
        yerel, genel = None, None
        for i, rg in enumerate(ref_gri):
            dx, _, guc = kayma_olc(rg, g)
            if abs(dx) >= w / 4:
                continue
            if genel is None or guc > genel[0]:
                genel = (guc, i - j)
            if abs(i - j) <= 2 and (yerel is None or guc > yerel[0]):
                yerel = (guc, i - j)
        en_iyi = yerel if (yerel and (genel is None or genel[0] < 1.5 * yerel[0])) else genel
        if en_iyi:
            gucler.append(en_iyi[0])
            farklar.append(en_iyi[1])
    if not farklar:
        return 0, 0.0
    return int(round(np.median(farklar))), float(np.mean(gucler))


def govdeyi_bul(kare: np.ndarray, esik: float, tahmin_x: int, arama: int = 80) -> int:
    """Tahmin edilen yerin ±arama pikseli içinde, alt bölgede en çok bitki pikseli olan sütun = gövde."""
    h, w = kare.shape[:2]
    m = canlilik_haritasi(kare[int(h * 0.60) : int(h * 0.85)]) > esik
    x0, x1 = max(tahmin_x - arama, 0), min(tahmin_x + arama, w)
    if x1 - x0 < 5:
        return tahmin_x
    profil = cv2.GaussianBlur(m[:, x0:x1].sum(axis=0).astype(np.float32).reshape(1, -1), (0, 0), sigmaX=4).ravel()
    return x0 + int(np.argmax(profil)) if profil.max() > 0.2 * m.shape[0] else tahmin_x


def gunu_kur(ham: Path, gun: str, aralik: int):
    griler = duraklari_oku(ham / gun, aralik=aralik)
    if len(griler) < 2:
        return None
    renkliler = renkli_duraklar(ham / gun, sorted(griler))
    pano, orta = serit_panorama(renkliler, griler)
    return {"pano": pano, "orta": orta, "kareler": renkliler}


def bitkiyi_olc(kare: np.ndarray, esik: float, x0: int, x1: int, govde_x: int, alt_kesim: float, ust_kesim: float = 0.12):
    """Tek karede, [x0, x1) sütun bandında, gövdeye bağlı bitki parçalarını sayar."""
    h, w = kare.shape[:2]
    can = canlilik_haritasi(kare)
    maske = can > esik
    maske[: int(h * ust_kesim)] = False
    maske[int(h * (1 - alt_kesim)) :] = False
    maske[:, :x0] = False
    maske[:, x1:] = False
    maske = cv2.morphologyEx(maske.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, etiket = cv2.connectedComponents(maske, connectivity=8)
    # Gövde şeridi: gövde sütunu ±25 px, görüntünün alt-orta kısmı
    gs0, gs1 = max(govde_x - 25, 0), min(govde_x + 25, w)
    serit = etiket[int(h * 0.45) : int(h * (1 - alt_kesim)), gs0:gs1]
    tutulan = set(np.unique(serit)) - {0}
    if not tutulan:  # gövde bulunamadıysa bandın hepsini kullan (kontrol görselinde görülür)
        tutulan = set(range(1, n))
    bitki = np.isin(etiket, list(tutulan))
    atilan = (etiket > 0) & ~bitki
    alan = int(bitki.sum())
    ort_can = float(can[bitki].mean()) if alan else float("nan")
    return alan, ort_can, bitki, atilan


def main() -> int:
    ap = argparse.ArgumentParser(description="Mısır bitkilerini tek kareden ölçer (alan + canlılık).")
    ap.add_argument("--gunler", nargs="+", required=True)
    ap.add_argument("--deneme", type=int, default=3)
    ap.add_argument("--aralik", type=int, default=29, help="Dikey tarama döngüsü (Deneme 1: 40, Deneme 3: 29)")
    ap.add_argument("--alt-kesim", type=float, default=0.10, help="Alttan dışarıda bırakılan pay (saksılar)")
    args = ap.parse_args()

    ham = PROJECT_ROOT / "data" / "raw" / "misir" / f"trial{args.deneme:03d}"
    cikti = PROJECT_ROOT / "outputs" / "misir"
    cikti.mkdir(parents=True, exist_ok=True)
    gunler = sorted(args.gunler)
    ilk_gun = date.fromisoformat(gunler[0])

    ref = gunu_kur(ham, gunler[0], args.aralik)
    if ref is None:
        print(f"[HATA] Referans gün {gunler[0]} için kare yok.")
        return 1
    ref_maske, _ = bitki_maskesi(canlilik_haritasi(ref["pano"]))
    ref_govde = govde_konumlari(ref_maske)
    ref_sinir = [0] + [(a + b) // 2 for a, b in zip(ref_govde, ref_govde[1:])] + [ref["pano"].shape[1]]
    print(f"Referans {gunler[0]}: gövdeler x = {ref_govde}")

    satirlar = []
    for gun in gunler:
        g = ref if gun == gunler[0] else gunu_kur(ham, gun, args.aralik)
        if g is None:
            print(f"[UYARI] {gun}: kare yok, atlanıyor.")
            continue
        _, esik = bitki_maskesi(canlilik_haritasi(g["pano"]))
        if gun == gunler[0]:
            fark, guc = 0, 1.0
        else:
            fark, guc = durak_farki(ref, g)
        ref_s, gun_s = sorted(ref["kareler"]), sorted(g["kareler"])
        w = next(iter(g["kareler"].values())).shape[1]
        karolar = []
        bilgi = []
        for i in range(4):
            # Referansta bu bitkiyi en ortadan gösteren durak, ve bu gündeki karşılığı
            ri = min(range(len(ref_s)), key=lambda k: abs(ref["orta"][ref_s[k]] - ref_govde[i]))
            # O gün o durak yoksa (kamera farklı yerden başladıysa) en yakın mevcut durak kullanılır;
            # bitki o karenin kenarında da olsa görünüyorsa ölçülür, hiç görünmüyorsa "kadrajda yok".
            gj = min(max(ri - fark, 0), len(gun_s) - 1)
            ri = gj + fark
            gx = None
            if 0 <= ri < len(ref_s):
                s = gun_s[gj]
                # Referans karesi ile bu günün karesi arasındaki küçük kayma (aynı yeri mi gösteriyor?)
                dx, _, _ = kayma_olc(cv2.cvtColor(ref["kareler"][ref_s[ri]], cv2.COLOR_BGR2GRAY),
                                     cv2.cvtColor(g["kareler"][s], cv2.COLOR_BGR2GRAY))
                sol = ref["orta"][ref_s[ri]] - w // 2              # referans karenin panoramadaki sol kenarı
                tahmin = int(round(ref_govde[i] - sol + dx))
                f0 = max(int(round(ref_sinir[i] - sol + dx)), 0)
                f1 = min(int(round(ref_sinir[i + 1] - sol + dx)), w)
                if 0 <= tahmin < w:
                    fx = govdeyi_bul(g["kareler"][s], esik, tahmin)
                    gx = fx
            if gx is None or f1 - f0 < w // 10:
                alan, ort_can = float("nan"), float("nan")
                karo = np.full((400, 300, 3), 40, np.uint8)
                cv2.putText(karo, "kadrajda yok", (20, 200), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
            else:
                kare = g["kareler"][s]
                alan, ort_can, bitki, atilan = bitkiyi_olc(kare, esik, f0, f1, fx, args.alt_kesim)
                karo = kare.copy()
                karo[bitki] = (0.5 * karo[bitki] + 0.5 * np.array([0, 255, 0])).astype(np.uint8)
                karo[atilan] = (0.4 * karo[atilan] + 0.6 * np.array([0, 0, 255])).astype(np.uint8)
                cv2.line(karo, (fx, int(karo.shape[0] * 0.45)), (fx, karo.shape[0]), (0, 255, 255), 3)
                karo = karo[:, f0:f1]
                karo = cv2.resize(karo, (int(400 * karo.shape[1] / karo.shape[0]), 400))
            etiket = f"{i + 1} {DURUMLAR[i + 1]}" + (f"  #{s}" if alan == alan else "")
            cv2.rectangle(karo, (0, 0), (karo.shape[1], 30), (0, 0, 0), -1)
            cv2.putText(karo, etiket, (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            karolar.append(cv2.copyMakeBorder(karo, 0, 0, 0, 6, cv2.BORDER_CONSTANT, value=(255, 255, 255)))
            gun_no = (date.fromisoformat(gun) - ilk_gun).days
            satirlar.append({"gun": gun, "gun_no": gun_no, "bitki": i + 1, "durum": DURUMLAR[i + 1],
                             "alan_px": alan, "canlilik": round(ort_can, 4) if ort_can == ort_can else ort_can,
                             "durak_farki": fark})
            bilgi.append(alan)
        cv2.imwrite(str(cikti / f"olcum_kare_{gun}.jpg"), np.hstack(karolar))
        print(f"{gun}: başlangıç farkı {fark:+d} durak (eşleşme gücü {guc:.2f}) | alanlar {bilgi}")

    csv_yolu = cikti / f"olcum_kare_bitki_gunluk_trial{args.deneme:03d}.csv"
    with open(csv_yolu, "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=list(satirlar[0]))
        wr.writeheader()
        wr.writerows(satirlar)
    print(f"\n[TAMAM] Tablo: {csv_yolu}")

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.8))
    for b in range(1, 5):
        rs = [r for r in satirlar if r["bitki"] == b and r["alan_px"] == r["alan_px"]]
        if not rs:
            continue
        ilk = rs[0]["alan_px"] or 1
        stil = dict(color="#2a7ab9" if DURUMLAR[b] == "sulanan" else "#d9822b",
                    linestyle="-" if DURUMLAR[b] == "sulanan" else "--", marker="o" if b in (1, 2) else "s")
        ax1.plot([r["gun_no"] for r in rs], [r["alan_px"] / ilk for r in rs], label=f"Bitki {b} ({DURUMLAR[b]})", **stil)
        ax2.plot([r["gun_no"] for r in rs], [r["canlilik"] for r in rs], label=f"Bitki {b} ({DURUMLAR[b]})", **stil)
    ax1.set(title="Yaprak alanı (ilk güne göre kat)", xlabel=f"Gün ({ilk_gun} = 0)", ylabel="Alan / ilk gün alanı")
    ax2.set(title="Canlılık = (NIR − Mavi) / (NIR + Mavi)", xlabel=f"Gün ({ilk_gun} = 0)", ylabel="Ortalama canlılık")
    for ax in (ax1, ax2):
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
    fig.suptitle(f"NC State mısır kuraklık seti – Deneme {args.deneme} (tek kareden ölçüm)")
    fig.tight_layout()
    grafik = cikti / f"olcum_kare_grafik_trial{args.deneme:03d}.png"
    fig.savefig(grafik, dpi=130)
    print(f"[TAMAM] Grafik: {grafik}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
