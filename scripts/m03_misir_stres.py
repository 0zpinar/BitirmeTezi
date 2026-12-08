r"""M03 Hafta 6: Mısır ölçümlerine (alan + canlılık) stres alarmını uygular, renk alarmıyla karşılaştırır.

Girdi: outputs/misir/olcum_bitki_gunluk.csv (m03_misir_olcum.py üretir)
Çıktı: ekrana gün gün tablo + alarm günleri + erken tespit süresi; outputs/misir/stres_sonuc.csv

Eşleşmeler (susuz -> kontrol): 2 -> 3 (güvenilir çift, makale de bunu kullanıyor), 4 -> 1 (kenar bitkileri, daha az güvenilir)
Rapor karşılığı: F04, Bölüm 5.2 Geçerleme, Bölüm 8.2 Hafta 6–7. Sorumlu: Sinan Kabak

Çalıştırma:
    .\.venv\Scripts\python.exe scripts\m03_misir_stres.py
    .\.venv\Scripts\python.exe scripts\m03_misir_stres.py --esik 0.30 --ust-uste 2
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
from m03.stres import gunluk_buyume_hizi, renk_alarmi, stres_alarmi  # noqa: E402

CIFTLER = [(2, 3, "güvenilir çift"), (4, 1, "kenar bitkileri, kesik kadraj")]


def main() -> int:
    ap = argparse.ArgumentParser(description="Mısır ölçümlerine stres alarmını uygular.")
    ap.add_argument("--esik", type=float, default=0.15, help="Büyüme alarmı: kontrolden % kaç yavaşsa şüpheli")
    ap.add_argument("--renk-esik", type=float, default=0.05, help="Renk alarmı: canlılık kontrolden % kaç düşükse")
    ap.add_argument("--ust-uste", type=int, default=2, help="Kaç gün üst üste şüpheli olunca alarm")
    args = ap.parse_args()

    tablo = PROJECT_ROOT / "outputs" / "misir" / "olcum_bitki_gunluk.csv"
    with open(tablo, encoding="utf-8") as f:
        satirlar = list(csv.DictReader(f))
    bitki = {b: sorted((r for r in satirlar if int(r["bitki"]) == b), key=lambda r: int(r["gun_no"])) for b in range(1, 5)}

    sonuclar = []
    for susuz, kontrol, aciklama in CIFTLER:
        s, k = bitki[susuz], bitki[kontrol]
        gunler = [r["gun"] for r in s]
        hs = gunluk_buyume_hizi([float(r["alan_px"]) for r in s])
        hk = gunluk_buyume_hizi([float(r["alan_px"]) for r in k])
        cs = [float(r["canlilik"]) for r in s]
        ck = [float(r["canlilik"]) for r in k]

        print(f"\n=== Bitki {susuz} (susuz) ile Bitki {kontrol} (sulanan) — {aciklama}")
        print("  gün          büyüme susuz  büyüme kontrol  oran   canlılık susuz/kontrol")
        for i in range(len(hs)):
            oran = hs[i] / hk[i] if hk[i] > 0 else float("nan")
            isaret = "  <- yavaş" if hk[i] > 0 and hs[i] < (1 - args.esik) * hk[i] else ""
            print(f"  {gunler[i + 1]}   {hs[i]:+7.1%}       {hk[i]:+7.1%}     {oran:5.2f}   "
                  f"{cs[i + 1]:.3f} / {ck[i + 1]:.3f}{isaret}")

        b_alarm = stres_alarmi(hs, hk, esik=args.esik, ust_uste=args.ust_uste)
        r_alarm = renk_alarmi(cs, ck, esik=args.renk_esik, ust_uste=args.ust_uste)
        son_gun = len(gunler) - 1
        b_metin = f"gün {b_alarm} ({gunler[b_alarm]})" if b_alarm is not None else "yok"
        r_metin = f"gün {r_alarm} ({gunler[r_alarm]})" if r_alarm is not None else f"yok (gün {son_gun}'e kadar)"
        if b_alarm is not None and r_alarm is not None:
            erken = f"{r_alarm - b_alarm} gün"
        elif b_alarm is not None:
            erken = f"en az {son_gun - b_alarm} gün (renk alarmı hiç gelmedi)"
        else:
            erken = "hesaplanamaz (büyüme alarmı yok)"
        print(f"  -> Büyüme alarmı: {b_metin} | Renk alarmı: {r_metin} | Erken tespit: {erken}")
        sonuclar.append({"susuz": susuz, "kontrol": kontrol, "esik": args.esik, "ust_uste": args.ust_uste,
                         "buyume_alarm_gun": b_alarm, "renk_alarm_gun": r_alarm, "erken_tespit": erken})

    cikti = PROJECT_ROOT / "outputs" / "misir" / "stres_sonuc.csv"
    with open(cikti, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(sonuclar[0]))
        w.writeheader()
        w.writerows(sonuclar)
    print(f"\n[TAMAM] {cikti}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
