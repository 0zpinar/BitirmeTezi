r"""M03 Hafta 6: Mısır setinden seçili günlerin taramasından seyrek örnek kare indirir ve temas sayfası yapar.

Neden: Kamera her oturumda ray üzerinde ~1120 kare çekerek tarama yapıyor. Hangi kare numarasında
hangi bitkinin göründüğünü bilmiyoruz. Her N karede bir kare indirip tek bir "temas sayfasına"
(küçük resimlerden oluşan ızgara) diziyoruz; tarama düzenini gözle görüyoruz.

Önce `m03_misir_listele.py` çalıştırılmış olmalı (outputs/misir/liste_trial001.json).
Rapor karşılığı: Bölüm 2.1 (mısır seti = asıl test), F04, Bölüm 8.2 Hafta 6–7. Sorumlu: Sinan Kabak

Çalıştırma:
    .\.venv\Scripts\python.exe scripts\m03_misir_ornekle.py --gunler 2020-10-14 --adim 20
    .\.venv\Scripts\python.exe scripts\m03_misir_ornekle.py --gunler 2020-10-14 2020-10-19 2020-10-25 --adim 40
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

ZENODO_URL = "https://zenodo.org/api/records/10991581/files/{ad}/content"
# Dosya adı örneği: pic_2020-10-14T10_39_39_388Z_000123.jpg  -> oturum = başlangıç zamanı, 000123 = sıra no
AD_DESENI = re.compile(r"pic_(\d{4}-\d{2}-\d{2})T(\d{2})_(\d{2})_[\d_]+Z_(\d+)\.jpg$")


def oturumlara_ayir(adlar: list[str]) -> dict[str, list[tuple[int, str]]]:
    """Bir günün dosyalarını oturum başlangıç saatine göre gruplar: {"10:39": [(sira, ad), ...]}"""
    oturumlar: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for ad in adlar:
        m = AD_DESENI.search(ad)
        if m:
            _, saat, dakika, sira = m.groups()
            oturumlar[f"{saat}:{dakika}"].append((int(sira), ad))
    return {k: sorted(v) for k, v in sorted(oturumlar.items())}


def zip_ac(zip_adi: str, yerel_klasor: Path | None) -> zipfile.ZipFile:
    if yerel_klasor is not None:  # test için
        return zipfile.ZipFile(yerel_klasor / zip_adi)
    from prepare_datasets import _HTTPRangeStream  # Ahmed Taha'nın kısmi okuma sınıfı

    return zipfile.ZipFile(io.BufferedReader(_HTTPRangeStream(ZENODO_URL.format(ad=zip_adi)), buffer_size=262144))


def temas_sayfasi(kareler: list[tuple[int, np.ndarray]], baslik: str, sutun: int = 8, genislik: int = 220) -> np.ndarray:
    """Küçük resimleri ızgaraya dizer; her birinin üstüne kare numarasını yazar."""
    kucukler = []
    for sira, img in kareler:
        h, w = img.shape[:2]
        k = cv2.resize(img, (genislik, int(genislik * h / w)), interpolation=cv2.INTER_AREA)
        cv2.rectangle(k, (0, 0), (70, 22), (0, 0, 0), -1)
        cv2.putText(k, f"#{sira}", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
        kucukler.append(k)
    yukseklik = max(k.shape[0] for k in kucukler)
    bos = np.zeros((yukseklik, genislik, 3), np.uint8)
    kucukler = [cv2.copyMakeBorder(k, 0, yukseklik - k.shape[0], 0, 0, cv2.BORDER_CONSTANT) for k in kucukler]
    while len(kucukler) % sutun:
        kucukler.append(bos)
    satirlar = [np.hstack(kucukler[i : i + sutun]) for i in range(0, len(kucukler), sutun)]
    sayfa = np.vstack(satirlar)
    ust = np.full((36, sayfa.shape[1], 3), 255, np.uint8)
    cv2.putText(ust, baslik, (8, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2, cv2.LINE_AA)
    return np.vstack([ust, sayfa])


def main() -> int:
    ap = argparse.ArgumentParser(description="Mısır setinden seyrek örnek kare indirir ve temas sayfası yapar.")
    ap.add_argument("--gunler", nargs="+", required=True, help="Örn: 2020-10-14 2020-10-19")
    ap.add_argument("--adim", type=int, default=20, help="Her kaç karede bir indirilsin")
    ap.add_argument("--bas", type=int, default=0, help="Başlangıç kare numarası")
    ap.add_argument("--son", type=int, default=None, help="Bitiş kare numarası (dahil)")
    ap.add_argument("--deneme", type=int, default=1, choices=[1, 2, 3])
    ap.add_argument("--oturum", default=None,
                    help="Oturum saati (UTC), örn. 20:10. Verilmezse en çok kareli oturum seçilir. "
                         "Günler arası karşılaştırmada hep aynı saati seçmek için kullanılır (gün içi büyüme farkı).")
    ap.add_argument("--yerel-zip-klasoru", type=Path, default=None, help="(Test için) zip'lerin yerel klasörü")
    args = ap.parse_args()

    liste_yolu = PROJECT_ROOT / "outputs" / "misir" / f"liste_trial{args.deneme:03d}.json"
    if not liste_yolu.exists():
        print(f"[HATA] Önce listeleme betiğini çalıştır: {liste_yolu} yok.")
        return 1
    liste = json.loads(liste_yolu.read_text(encoding="utf-8"))

    ham_klasor = PROJECT_ROOT / "data" / "raw" / "misir" / f"trial{args.deneme:03d}"
    cikti = PROJECT_ROOT / "outputs" / "misir"

    for gun in args.gunler:
        # 1) Bu gün hangi zip'te?
        zip_adi = next((z for z, ozet in liste.items() if gun in ozet["tarihler"]), None)
        if zip_adi is None:
            print(f"[UYARI] {gun} listede yok, atlanıyor.")
            continue
        gunun_adlari = [a for a in liste[zip_adi]["tum_adlar"] if f"pic_{gun}T" in a]

        # 2) Oturumlara ayır, en çok kareli (tam tarama) oturumu seç
        oturumlar = oturumlara_ayir(gunun_adlari)
        print(f"\n=== {gun} ({zip_adi}) oturumlar: " + ", ".join(f"{s} -> {len(v)} kare" for s, v in oturumlar.items()))
        if args.oturum is not None:
            if args.oturum not in oturumlar:
                print(f"    [UYARI] {gun}: {args.oturum} oturumu yok, atlanıyor.")
                continue
            secilen_saat, kareler = args.oturum, oturumlar[args.oturum]
        else:
            secilen_saat, kareler = max(oturumlar.items(), key=lambda kv: len(kv[1]))
        son = args.son if args.son is not None else kareler[-1][0]
        secilenler = [(s, a) for s, a in kareler if args.bas <= s <= son and (s - args.bas) % args.adim == 0]
        print(f"    Seçilen oturum {secilen_saat} (UTC), her {args.adim} karede bir -> {len(secilenler)} kare indirilecek")

        # 3) Seçilen kareleri indir (zaten varsa tekrar indirme)
        gun_klasoru = ham_klasor / gun
        gun_klasoru.mkdir(parents=True, exist_ok=True)
        okunanlar: list[tuple[int, np.ndarray]] = []
        with zip_ac(zip_adi, args.yerel_zip_klasoru) as zf:
            for i, (sira, ad) in enumerate(secilenler, 1):
                hedef = gun_klasoru / Path(ad).name
                if not hedef.exists():
                    hedef.write_bytes(zf.read(ad))
                img = cv2.imdecode(np.frombuffer(hedef.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
                if img is not None:
                    okunanlar.append((sira, img))
                print(f"\r    indirildi {i}/{len(secilenler)}", end="", flush=True)
        print()

        # 4) Temas sayfası
        sayfa = temas_sayfasi(okunanlar, f"{gun} oturum {secilen_saat} UTC - #{args.bas}..#{son}, her {args.adim}. kare")
        sayfa_yolu = cikti / f"temas_{gun}_{args.bas}-{son}_adim{args.adim}.jpg"
        cv2.imwrite(str(sayfa_yolu), sayfa, [cv2.IMWRITE_JPEG_QUALITY, 85])
        print(f"    [TAMAM] Temas sayfası: {sayfa_yolu}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
