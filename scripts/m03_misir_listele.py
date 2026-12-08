r"""M03 Hafta 6: NC State mısır kuraklık seti (Zenodo 10991581) zip'lerini İNDİRMEDEN listeler.

Neden: Set 17 GB. Hangi zip'te hangi günler ve kaç kare var, önce bunu görmek istiyoruz.
ZIP dosyasının sonunda bir "içindekiler" bölümü vardır; HTTP Range ile yalnızca o kısım
okunur (birkaç yüz KB). Okuma için Ahmed Taha'nın `_HTTPRangeStream` sınıfı kullanılır.

Rapor karşılığı: Bölüm 2.1 (Maize Drought Stress Dataset = "asıl test"), F04, Bölüm 8.2 Hafta 6–7.
Sorumlu: Sinan Kabak

Çalıştırma:
    .\.venv\Scripts\python.exe scripts\m03_misir_listele.py                # Trial001'in 5 zip'i
    .\.venv\Scripts\python.exe scripts\m03_misir_listele.py --deneme 2      # Trial002
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
import zipfile
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

# Zenodo'daki dosya sayıları: Trial001 -> 5 zip, Trial002 -> 3 zip, Trial003 -> 3 zip
ZIP_SAYISI = {1: 5, 2: 3, 3: 3}
ZENODO_URL = "https://zenodo.org/api/records/10991581/files/{ad}/content"

# Dosya adındaki tarihi yakalamak için: 2020-10-14, 2020_10_14 veya 20201014 biçimleri
TARIH_DESENI = re.compile(r"(20\d{2})[-_]?(\d{2})[-_]?(\d{2})")


def zip_ac(kaynak: str) -> zipfile.ZipFile:
    """Kaynak bir web adresiyse HTTP Range ile, yerel dosyaysa doğrudan açar."""
    if kaynak.startswith("http"):
        from prepare_datasets import _HTTPRangeStream  # Ahmed Taha'nın kısmi okuma sınıfı

        return zipfile.ZipFile(io.BufferedReader(_HTTPRangeStream(kaynak), buffer_size=65536))
    return zipfile.ZipFile(kaynak)


def tarih_bul(dosya_adi: str) -> str:
    eslesme = TARIH_DESENI.search(dosya_adi)
    if not eslesme:
        return "tarih-yok"
    yil, ay, gun = eslesme.groups()
    return f"{yil}-{ay}-{gun}"


def zip_ozeti(zf: zipfile.ZipFile) -> dict:
    """Zip içindeki görüntüleri klasöre ve tarihe göre sayar."""
    goruntuler = [
        bilgi for bilgi in zf.infolist()
        if not bilgi.is_dir() and bilgi.filename.lower().endswith((".png", ".jpg", ".jpeg", ".tif", ".tiff"))
    ]
    adlar = sorted(b.filename for b in goruntuler)
    klasor_sayilari = Counter(str(Path(ad).parent) for ad in adlar)
    tarih_sayilari = Counter(tarih_bul(ad) for ad in adlar)
    return {
        "toplam_dosya": len(zf.infolist()),
        "goruntu_sayisi": len(adlar),
        "toplam_boyut_mb": round(sum(b.file_size for b in goruntuler) / 1e6, 1),
        "klasorler": dict(sorted(klasor_sayilari.items())),
        "tarihler": dict(sorted(tarih_sayilari.items())),
        "ilk_dosyalar": adlar[:3],
        "son_dosyalar": adlar[-3:],
        "tum_adlar": adlar,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="NC State mısır kuraklık zip'lerini indirmeden listeler.")
    ap.add_argument("--deneme", type=int, default=1, choices=[1, 2, 3], help="Deneme (Trial) numarası")
    ap.add_argument("--yerel", type=Path, default=None, help="(Test için) zip yerine yerel bir zip dosyası")
    ap.add_argument("--cikti", type=Path, default=PROJECT_ROOT / "outputs" / "misir")
    args = ap.parse_args()
    args.cikti.mkdir(parents=True, exist_ok=True)

    if args.yerel is not None:
        kaynaklar = [(args.yerel.name, str(args.yerel))]
    else:
        kaynaklar = []
        for k in range(1, ZIP_SAYISI[args.deneme] + 1):
            ad = f"Trial{args.deneme:03d}_{k}.zip"
            kaynaklar.append((ad, ZENODO_URL.format(ad=ad)))

    hepsi = {}
    for ad, kaynak in kaynaklar:
        print(f"\n=== {ad} okunuyor (sadece içindekiler bölümü) ...")
        with zip_ac(kaynak) as zf:
            ozet = zip_ozeti(zf)
        hepsi[ad] = ozet
        print(f"  Görüntü sayısı : {ozet['goruntu_sayisi']}  (toplam {ozet['toplam_boyut_mb']} MB)")
        print("  Tarihe göre    :")
        for tarih, sayi in ozet["tarihler"].items():
            print(f"     {tarih}: {sayi} kare")
        print("  Klasörler      :")
        for klasor, sayi in list(ozet["klasorler"].items())[:12]:
            print(f"     {klasor}: {sayi}")
        if len(ozet["klasorler"]) > 12:
            print(f"     ... (+{len(ozet['klasorler']) - 12} klasör daha)")
        print(f"  İlk dosyalar   : {ozet['ilk_dosyalar']}")
        print(f"  Son dosyalar   : {ozet['son_dosyalar']}")

    cikti_dosyasi = args.cikti / f"liste_trial{args.deneme:03d}.json"
    cikti_dosyasi.write_text(json.dumps(hepsi, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n[TAMAM] Tam dosya listesi kaydedildi: {cikti_dosyasi}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
