r"""M03 Hafta 6: Mısır ölçümlerine (alan + canlılık) stres alarmını uygular, renk alarmıyla karşılaştırır.

Girdi: outputs/misir/olcum_bitki_gunluk_trialXXX.csv (m03_misir_olcum.py üretir)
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
from m03.stres import (  # noqa: E402
    alarm_basarisi, gunluk_buyume_hizi, gunluk_buyume_miktari, renk_alarmi, stres_alarmi, supheli_araliklar,
)
CIFTLER = [(2, 3, "güvenilir çift"), (4, 1, "kenar bitkileri, kesik kadraj")]


def main() -> int:
    ap = argparse.ArgumentParser(description="Mısır ölçümlerine stres alarmını uygular.")
    ap.add_argument("--esik", type=float, default=0.15, help="Büyüme alarmı: kontrolden % kaç yavaşsa şüpheli")
    ap.add_argument("--renk-esik", type=float, default=0.05, help="Renk alarmı: canlılık kontrolden % kaç düşükse")
    ap.add_argument("--ust-uste", type=int, default=2, help="Kaç gün üst üste şüpheli olunca alarm")
    ap.add_argument("--deneme", type=int, default=1, help="Hangi denemenin ölçümleri (Trial 1, 2, 3)")
    ap.add_argument("--kuraklik-gun", type=int, default=None,
                    help="Kuraklığın başladığı gün numarası (ilk gün = 0). Deneme 3: 3 (20 Aralık). Öncesindeki alarm yanlış alarmdır.")
    ap.add_argument("--olcu", choices=["piksel", "yuzde"], default="piksel",
                    help="Büyüme nasıl karşılaştırılsın: piksel = günde kaç piksel (Hafta 7, varsayılan), yuzde = Hafta 6 yöntemi")
    args = ap.parse_args()

    klasor = PROJECT_ROOT / "outputs" / "misir"
    tablo = klasor / f"olcum_kare_bitki_gunluk_trial{args.deneme:03d}.csv"   # 7. hafta: tek kareden ölçüm (tercih)
    if not tablo.exists():
        tablo = klasor / f"olcum_bitki_gunluk_trial{args.deneme:03d}.csv"    # 6. hafta: panoramadan ölçüm
    if not tablo.exists() and args.deneme == 1:
        tablo = klasor / "olcum_bitki_gunluk.csv"
    print(f"Ölçüm tablosu: {tablo.name}")
    with open(tablo, encoding="utf-8") as f:
        satirlar = list(csv.DictReader(f))
    bitki = {b: {int(r["gun_no"]): r for r in satirlar if int(r["bitki"]) == b} for b in range(1, 5)}

    def sayi(r, alan):
        try:
            v = float(r[alan])
        except (TypeError, ValueError):
            return float("nan")
        return v

    sonuclar = []
    tum_tahmin, tum_gercek = [], []   # F1 için bütün çiftlerin aralıkları
    for susuz, kontrol, aciklama in CIFTLER:
        # İki bitkinin de ölçüldüğü günler (bir bitki o gün kadrajda yoksa o gün atlanır)
        ortak = sorted(g for g in bitki[susuz] if g in bitki[kontrol]
                       and sayi(bitki[susuz][g], "alan_px") > 0 and sayi(bitki[kontrol][g], "alan_px") > 0)
        if len(ortak) < 3:
            print(f"\n=== Bitki {susuz} / {kontrol}: yeterli ortak gün yok, atlandı.")
            continue
        s = [bitki[susuz][g] for g in ortak]
        k = [bitki[kontrol][g] for g in ortak]
        gunler = [r["gun"] for r in s]
        if args.olcu == "piksel":
            hs = gunluk_buyume_miktari([sayi(r, "alan_px") for r in s], ortak)   # günde kaç piksel
            hk = gunluk_buyume_miktari([sayi(r, "alan_px") for r in k], ortak)
        else:
            hs = gunluk_buyume_hizi([sayi(r, "alan_px") for r in s])             # yüzde (Hafta 6)
            hk = gunluk_buyume_hizi([sayi(r, "alan_px") for r in k])
        cs = [sayi(r, "canlilik") for r in s]
        ck = [sayi(r, "canlilik") for r in k]

        print(f"\n=== Bitki {susuz} (susuz) ile Bitki {kontrol} (sulanan) — {aciklama}")
        print("  aralık                     büyüme susuz  büyüme kontrol  oran   canlılık s/k     dönem")
        for i in range(len(hs)):
            oran = hs[i] / hk[i] if hk[i] > 0 else float("nan")
            isaret = "  <- yavaş" if hk[i] > 0 and hs[i] < (1 - args.esik) * hk[i] else ""
            donem = ""
            if args.kuraklik_gun is not None:
                if ortak[i + 1] < args.kuraklik_gun:
                    donem = "kuraklık ÖNCESİ"
                elif ortak[i] >= args.kuraklik_gun:
                    donem = "kuraklık sırasında"
                else:
                    donem = "geçiş (F1'e katılmaz)"
            if args.olcu == "piksel":
                bs, bk = f"{hs[i]:+8.0f} px", f"{hk[i]:+8.0f} px"
            else:
                bs, bk = f"{hs[i]:+7.1%}", f"{hk[i]:+7.1%}"
            print(f"  {gunler[i]} -> {gunler[i + 1]}   {bs}     {bk}     {oran:5.2f}   "
                  f"{cs[i + 1]:.3f}/{ck[i + 1]:.3f}  {donem}{isaret}")

        b_idx = stres_alarmi(hs, hk, esik=args.esik, ust_uste=args.ust_uste)
        r_idx = renk_alarmi(cs, ck, esik=args.renk_esik, ust_uste=args.ust_uste)
        b_alarm = ortak[b_idx] if b_idx is not None else None   # gerçek gün numarası
        r_alarm = ortak[r_idx] if r_idx is not None else None
        son_gun = ortak[-1]
        b_metin = f"gün {b_alarm} ({bitki[susuz][b_alarm]['gun']})" if b_alarm is not None else "yok"
        r_metin = f"gün {r_alarm} ({bitki[susuz][r_alarm]['gun']})" if r_alarm is not None else f"yok (gün {son_gun}'e kadar)"
        if b_alarm is not None and r_alarm is not None:
            erken = f"{r_alarm - b_alarm} gün"
        elif b_alarm is not None:
            erken = f"en az {son_gun - b_alarm} gün (renk alarmı hiç gelmedi)"
        else:
            erken = "hesaplanamaz (büyüme alarmı yok)"
        if args.kuraklik_gun is not None and b_alarm is not None and b_alarm < args.kuraklik_gun:
            erken += " | DİKKAT: alarm kuraklık başlamadan önce -> YANLIŞ ALARM"
        print(f"  -> Büyüme alarmı: {b_metin} | Renk alarmı: {r_metin} | Erken tespit: {erken}")
        sonuclar.append({"susuz": susuz, "kontrol": kontrol, "olcu": args.olcu, "esik": args.esik, "ust_uste": args.ust_uste,
                         "buyume_alarm_gun": b_alarm, "renk_alarm_gun": r_alarm, "erken_tespit": erken})


        if args.kuraklik_gun is not None:
            kd = args.kuraklik_gun
            # Gerçek durum: aralık tamamen kuraklık öncesindeyse "stres yok", tamamen kuraklık içindeyse "stres var".
            # Kuraklığın başladığı günü içine alan aralık (geçiş) iki tarafa da ait olmadığı için F1'e katılmaz.
            supheli = supheli_araliklar(hs, hk, args.esik)
            secilen = [i for i in range(len(hs)) if ortak[i + 1] < kd or ortak[i] >= kd]
            tahmin = [bool(supheli[i]) for i in secilen]
            gercek = [ortak[i] >= kd for i in secilen]
            b = alarm_basarisi(tahmin, gercek)
            tum_tahmin += tahmin
            tum_gercek += gercek
            print(f"  -> F1 = {b['f1']:.2f} (kesinlik {b['kesinlik']:.2f}, duyarlılık {b['duyarlilik']:.2f}; "
                  f"DP {b['dp']}, YP {b['yp']}, YN {b['yn']}, DN {b['dn']}; {len(secilen)} aralık)")
            sonuclar[-1]["f1"] = round(b["f1"], 3)

    if tum_tahmin:
        b = alarm_basarisi(tum_tahmin, tum_gercek)
        print(f"\n=== Toplam ({args.olcu}, iki çift): F1 = {b['f1']:.2f} (hedef >= 0,88) | kesinlik {b['kesinlik']:.2f}, "
              f"duyarlılık {b['duyarlilik']:.2f} | DP {b['dp']}, YP {b['yp']}, YN {b['yn']}, DN {b['dn']}")
        
    cikti = PROJECT_ROOT / "outputs" / "misir" / f"stres_sonuc_trial{args.deneme:03d}_{args.olcu}.csv"
    with open(cikti, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(sonuclar[0]))
        w.writeheader()
        w.writerows(sonuclar)
    print(f"\n[TAMAM] {cikti}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
