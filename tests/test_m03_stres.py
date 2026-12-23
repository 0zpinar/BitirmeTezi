"""M03 stres alarmı (F04) birim testleri. Cevabı bilinen küçük örneklerle."""

import numpy as np
import pytest

from m03.stres import (
    alarm_basarisi, gunluk_buyume_hizi, gunluk_buyume_miktari, renk_alarmi, stres_alarmi, supheli_araliklar,
)

def test_buyume_hizi_basit():
    # 100 -> 110 -> 121: her gün %10
    assert np.allclose(gunluk_buyume_hizi([100, 110, 121]), [0.10, 0.10])


def test_buyume_hizi_bozuk_alan_hata_verir():
    with pytest.raises(ValueError):
        gunluk_buyume_hizi([100, 0, 120])
    with pytest.raises(ValueError):
        gunluk_buyume_hizi([100])


def test_ayni_buyuyen_bitkilerde_alarm_yok():
    hiz = np.full(8, 0.10)
    assert stres_alarmi(hiz, hiz) is None


def test_kurakliktan_sonra_alarm_dogru_gunde():
    kontrol = np.full(8, 0.10)
    susuz = np.array([0.10, 0.10, 0.10, 0.05, 0.04, 0.03, 0.02, 0.01])  # 3. aralıktan itibaren yavaş
    # Şüpheli aralıklar: 3 ve 4 -> ikinci şüpheli aralık (i=4) gün 5'in fotoğrafıyla kesinleşir
    assert stres_alarmi(susuz, kontrol, esik=0.15, ust_uste=2) == 5


def test_tek_gunluk_dusus_yanlis_alarm_vermez():
    kontrol = np.full(8, 0.10)
    susuz = np.full(8, 0.10)
    susuz[3] = 0.01  # tek günlük gürültü
    assert stres_alarmi(susuz, kontrol, ust_uste=2) is None
    assert stres_alarmi(susuz, kontrol, ust_uste=1) == 4  # ust_uste=1 olsaydı kanardı


def test_kontrol_buyumediyse_o_gun_karsilastirilmaz():
    kontrol = np.array([0.10, -0.02, 0.10, 0.10])
    susuz = np.array([0.05, 0.05, 0.10, 0.10])
    assert stres_alarmi(susuz, kontrol, ust_uste=2) is None


def test_esik_buyudukce_alarm_gecikir_veya_kaybolur():
    kontrol = np.full(6, 0.10)
    susuz = np.array([0.10, 0.08, 0.08, 0.06, 0.06, 0.06])  # %20 sonra %40 yavaş
    assert stres_alarmi(susuz, kontrol, esik=0.15) == 3
    assert stres_alarmi(susuz, kontrol, esik=0.30) == 5
    assert stres_alarmi(susuz, kontrol, esik=0.50) is None


def test_renk_alarmi_sararma_gununu_bulur():
    kontrol = np.full(8, 0.40)
    susuz = np.array([0.40, 0.40, 0.40, 0.40, 0.40, 0.36, 0.35, 0.34])  # 5. günden itibaren %10 düşük
    assert renk_alarmi(susuz, kontrol, esik=0.05, ust_uste=2) == 6
    assert renk_alarmi(kontrol, kontrol) is None




def test_buyume_miktari_basit():
    # 100 -> 110 -> 125: önce 10, sonra 15 piksel büyüdü
    assert np.allclose(gunluk_buyume_miktari([100, 110, 125]), [10, 15])


def test_buyume_miktari_eksik_gun_bolunur():
    # Günler 0, 1, 3 (2. gün eksik): son aralık iki gün -> 20 piksel / 2 gün = günde 10
    assert np.allclose(gunluk_buyume_miktari([100, 110, 130], gunler=[0, 1, 3]), [10, 10])


def test_buyume_miktari_bozuk_girdi_hata_verir():
    with pytest.raises(ValueError):
        gunluk_buyume_miktari([100, 0, 120])
    with pytest.raises(ValueError):
        gunluk_buyume_miktari([100, 110], gunler=[1, 1])


def test_piksel_yontemi_boy_farkinda_yanlis_alarm_vermez():
    # Deneme 3'teki durum: büyük ve küçük bitki her gün AYNI miktarda (+7000 piksel) büyüyor, ikisi de sağlıklı.
    buyuk = [36000, 43000, 50000, 57000]
    kucuk = [15000, 22000, 29000, 36000]
    # Yüzde yöntemi küçük bitkiyi "hızlı" sanıyor -> yanlış alarm
    assert stres_alarmi(gunluk_buyume_hizi(buyuk), gunluk_buyume_hizi(kucuk)) is not None
    # Piksel yöntemi doğru: alarm yok
    assert stres_alarmi(gunluk_buyume_miktari(buyuk), gunluk_buyume_miktari(kucuk)) is None

    
def test_alarm_basarisi_elle_hesapla_ayni():
    # 5 aralık: alarm 2 kez haklı (DP), 1 kez boşuna (YP), 1 kez kaçırdı (YN), 1 kez doğru sustu (DN)
    b = alarm_basarisi([True, False, True, True, False], [True, False, True, False, True])
    assert (b["dp"], b["yp"], b["yn"], b["dn"]) == (2, 1, 1, 1)
    assert b["kesinlik"] == pytest.approx(2 / 3)
    assert b["duyarlilik"] == pytest.approx(2 / 3)
    assert b["f1"] == pytest.approx(2 / 3)


def test_alarm_basarisi_kusursuz_ve_hic_alarm_yok():
    assert alarm_basarisi([True, False], [True, False])["f1"] == 1.0
    # Hiç alarm vermeyen sistem: sıfıra bölme hatası olmamalı, F1 = 0
    assert alarm_basarisi([False, False], [True, False])["f1"] == 0.0


def test_supheli_araliklar_stres_alarmi_ile_ayni_kural():
    susuz = np.array([10.0, 5.0, 4.0, 9.0])
    kontrol = np.array([10.0, 10.0, 10.0, 10.0])
    assert supheli_araliklar(susuz, kontrol, esik=0.15).tolist() == [False, True, True, False]
    assert stres_alarmi(susuz, kontrol, esik=0.15, ust_uste=2) == 3   # 2. ve 3. aralık üst üste şüpheliif __name__ == "__main__":


if __name__ == "__main__":
    from pathlib import Path
    import sys

    import pytest

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    raise SystemExit(pytest.main([__file__, "-v"]))
