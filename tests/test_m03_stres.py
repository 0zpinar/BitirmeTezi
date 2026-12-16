"""M03 stres alarmı (F04) birim testleri. Cevabı bilinen küçük örneklerle."""

import numpy as np
import pytest

from m03.stres import gunluk_buyume_hizi, renk_alarmi, stres_alarmi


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


if __name__ == "__main__":
    from pathlib import Path
    import sys

    import pytest

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    raise SystemExit(pytest.main([__file__, "-v"]))
