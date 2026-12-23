"""M03: Stres alarmı (F04) — ilk sürüm. Sorumlu: Sinan Kabak

Fikir: Susuz kalan bitki sararmadan ÖNCE yavaş büyür. Bu yüzden her gün bitkinin büyüme hızını,
aynı odadaki sulanan "kontrol" bitkisinin büyüme hızıyla karşılaştırırız. Susuz bitki birkaç gün
üst üste belirgin şekilde geride kalırsa alarm veririz.

Rapor karşılığı: F04 (alarm renk değişiminden önce), Bölüm 5.2 Geçerleme, Bölüm 8.2 Hafta 6–7.
"""

from __future__ import annotations

import numpy as np


def gunluk_buyume_hizi(alanlar: list[float] | np.ndarray) -> np.ndarray:
    """Ardışık günlerin alanlarından günlük büyüme hızı (oran): (bugün / dün) - 1.

    Örnek: dün 100, bugün 110 piksel -> 0.10 (%10 büyüdü). Sonuç bir eksik uzunluktadır:
    hiz[i], gün i ile gün i+1 arasındaki büyümedir.
    """
    a = np.asarray(alanlar, dtype=float)
    if a.ndim != 1 or len(a) < 2:
        raise ValueError("En az iki günlük alan gerekli.")
    if not np.all(np.isfinite(a)) or np.any(a <= 0):
        raise ValueError("Alanlar pozitif ve sonlu olmalı (0, negatif veya NaN alan olmaz).")
    return a[1:] / a[:-1] - 1.0



def gunluk_buyume_miktari(alanlar: list[float] | np.ndarray, gunler: list[int] | None = None) -> np.ndarray:
    """Ardışık ölçümler arasında GÜNDE kaç piksel büyüdüğü: (bugün - dün) / gün farkı.

    Neden (Hafta 7, Deneme 3): Yüzde büyüme bitkinin boyuna bağlı; küçük bitki yüzde olarak hep daha
    hızlı büyür. Boyları farklı iki bitkiyi yüzdeyle karşılaştırmak kuraklık öncesinde yanlış alarm verdi.
    Piksel olarak büyüme miktarında bu sorun görülmedi.

    Örnek: dün 100, bugün 110 piksel -> 10. gunler verilirse (ör. [0, 1, 3]) iki günlük aralık ikiye bölünür.
    """
    a = np.asarray(alanlar, dtype=float)
    if a.ndim != 1 or len(a) < 2:
        raise ValueError("En az iki günlük alan gerekli.")
    if not np.all(np.isfinite(a)) or np.any(a <= 0):
        raise ValueError("Alanlar pozitif ve sonlu olmalı (0, negatif veya NaN alan olmaz).")
    g = np.arange(len(a), dtype=float) if gunler is None else np.asarray(gunler, dtype=float)
    if g.shape != a.shape or np.any(np.diff(g) <= 0):
        raise ValueError("gunler alanlarla aynı uzunlukta ve artan olmalı.")
    return np.diff(a) / np.diff(g)


def stres_alarmi(
    hiz_susuz: np.ndarray,
    hiz_kontrol: np.ndarray,
    esik: float = 0.15,
    ust_uste: int = 2,
) -> int | None:
    """Susuz bitkinin büyüme hızı, kontrolün (1 - esik) katının altına `ust_uste` gün üst üste
    düşerse alarm verir. Alarmın verildiği GÜN numarasını döndürür (gün 0 = ilk çekim); yoksa None.

    esik=0.15  -> "kontrolden %15'ten fazla yavaş büyüyorsa şüpheli gün"
    ust_uste=2 -> "tek günlük gürültüye kanma, iki gün üst üste olsun"

    Kontrol bitkisi o gün büyümemişse (hız <= 0, ör. ölçüm hatası) o gün karşılaştırılamaz,
    şüpheli sayılmaz ve sayaç sıfırlanır.
    """
    hiz_susuz = np.asarray(hiz_susuz, dtype=float)
    hiz_kontrol = np.asarray(hiz_kontrol, dtype=float)
    if hiz_susuz.shape != hiz_kontrol.shape:
        raise ValueError("İki bitkinin gün sayısı aynı olmalı.")
    if not 0 < esik < 1 or ust_uste < 1:
        raise ValueError("esik 0 ile 1 arasında, ust_uste en az 1 olmalı.")

    sayac = 0
    for i, (s, k) in enumerate(zip(hiz_susuz, hiz_kontrol)):
        supheli = k > 0 and s < (1 - esik) * k
        sayac = sayac + 1 if supheli else 0
        if sayac >= ust_uste:
            return i + 1  # hiz[i] gün i -> i+1 arasını anlatır; alarmı gün i+1'in fotoğrafı görülünce veririz
    return None


def renk_alarmi(
    canlilik_susuz: np.ndarray,
    canlilik_kontrol: np.ndarray,
    esik: float = 0.05,
    ust_uste: int = 2,
) -> int | None:
    """Karşılaştırma için ESKİ yöntem (renk ölçümü referansı): susuz bitkinin canlılığı, kontrolün
    (1 - esik) katının altına `ust_uste` gün üst üste düşerse alarm. Alarm GÜN numarası ya da None.

    Not: Burada hız değil, o günkü renk DÜZEYİ karşılaştırılır (canlılık[i] = gün i).
    """
    s = np.asarray(canlilik_susuz, dtype=float)
    k = np.asarray(canlilik_kontrol, dtype=float)
    if s.shape != k.shape:
        raise ValueError("İki bitkinin gün sayısı aynı olmalı.")
    sayac = 0
    for gun, (sv, kv) in enumerate(zip(s, k)):
        sayac = sayac + 1 if (kv > 0 and sv < (1 - esik) * kv) else 0
        if sayac >= ust_uste:
            return gun
    return None






def supheli_araliklar(hiz_susuz: np.ndarray, hiz_kontrol: np.ndarray, esik: float = 0.15) -> np.ndarray:
    """Her aralık için "susuz bitki kontrolden belirgin yavaş mı?" sorusunun cevabı (True/False).

    stres_alarmi ile aynı kural: kontrol büyüdüyse ve susuz, kontrolün (1 - esik) katının altındaysa şüpheli.
    """
    s = np.asarray(hiz_susuz, dtype=float)
    k = np.asarray(hiz_kontrol, dtype=float)
    if s.shape != k.shape:
        raise ValueError("İki bitkinin aralık sayısı aynı olmalı.")
    return (k > 0) & (s < (1 - esik) * k)


def alarm_basarisi(tahmin: list[bool] | np.ndarray, gercek: list[bool] | np.ndarray) -> dict[str, float]:
    """Alarmın isabeti (F04, hedef F1 >= 0,88). Her aralık için tahmin (şüpheli mi?) ile gerçeği karşılaştırır.

    DP (doğru pozitif): stres var, alarm da dedi.   YP (yanlış pozitif): stres yok, alarm boşuna dedi.
    YN (yanlış negatif): stres var, alarm kaçırdı.  DN (doğru negatif): stres yok, alarm da demedi.
    Kesinlik = DP / (DP + YP): "alarm dediğinde ne kadar haklı?"
    Duyarlılık = DP / (DP + YN): "gerçek stresin ne kadarını yakaladı?"
    F1 = ikisinin harmonik ortalaması: biri bile kötüyse F1 düşük çıkar.
    """
    t = np.asarray(tahmin, dtype=bool)
    g = np.asarray(gercek, dtype=bool)
    if t.shape != g.shape:
        raise ValueError("Tahmin ve gerçek aynı uzunlukta olmalı.")
    dp = int(np.sum(t & g))
    yp = int(np.sum(t & ~g))
    yn = int(np.sum(~t & g))
    dn = int(np.sum(~t & ~g))
    kesinlik = dp / (dp + yp) if dp + yp else 0.0
    duyarlilik = dp / (dp + yn) if dp + yn else 0.0
    f1 = 2 * kesinlik * duyarlilik / (kesinlik + duyarlilik) if kesinlik + duyarlilik else 0.0
    return {"dp": dp, "yp": yp, "yn": yn, "dn": dn, "kesinlik": kesinlik, "duyarlilik": duyarlilik, "f1": f1}