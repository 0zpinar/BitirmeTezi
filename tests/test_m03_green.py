"""M03 Green teoremi kontrolü testleri: içerideki toplam büyüme == sınırdan çıkan akış.

Rapor karşılığı: Bölüm 3.1 (Green teoremi kontrolü), R01 C planı (sadece sınırdan büyüme).
Sorumlu: Sinan Kabak
"""

import numpy as np
import pytest

from m03.kinematics import compute_boundary_flux, compute_divergence, green_check

H, W = 100, 100
y, x = np.mgrid[0:H, 0:W]
cx, cy = (W - 1) / 2, (H - 1) / 2
YAPRAK = ((x - cx) ** 2 + (y - cy) ** 2) < 35 ** 2     # yuvarlak bir "yaprak" maskesi


def ok_haritasi(u, v):
    return np.dstack([u, v]).astype(np.float64)


def test_buyumede_iki_yol_ayni_sonucu_verir():
    a = 0.025
    sonuc = green_check(ok_haritasi(a * (x - cx), a * (y - cy)), YAPRAK)
    assert sonuc["uyum"] >= 0.95                         # rapor hedefi
    assert np.isclose(sonuc["buyume_hizi_sinirdan"], 2 * a, rtol=1e-6)


@pytest.mark.parametrize("hareket", ["kayma", "donme"])
def test_kayma_ve_donmede_sinirdan_net_akis_sifir(hareket):
    a = 0.05
    if hareket == "kayma":
        flow = ok_haritasi(np.full((H, W), 3.0), np.full((H, W), -2.0))   # bir taraftan giren öbür taraftan çıkar
    else:
        flow = ok_haritasi(-a * (y - cy), a * (x - cx))                   # oklar sınıra teğet
    sonuc = green_check(flow, YAPRAK)
    assert abs(sonuc["sinir_akisi"]) < 1e-6
    assert sonuc["uyum"] >= 0.95


def test_rastgele_ok_haritasinda_da_esitlik_gecerli():
    rng = np.random.default_rng(0)                        # tamamen düzensiz oklar
    flow = rng.normal(0.0, 1.0, size=(H, W, 2))
    assert green_check(flow, YAPRAK)["uyum"] >= 0.99
    assert green_check(flow, YAPRAK, sigma=2)["uyum"] >= 0.99


def test_ici_bozuk_olsa_da_sinirdan_buyume_dogru_bulunur():
    # R01: yaprağın içi düz yeşil, optik akış orada hareketi göremiyor (oklar 0)
    a = 0.025
    u, v = a * (x - cx), a * (y - cy)
    ic_bolge = ((x - cx) ** 2 + (y - cy) ** 2) < 30 ** 2   # yaprağın ortadaki ~%75'i
    u, v = np.where(ic_bolge, 0.0, u), np.where(ic_bolge, 0.0, v)
    flow = ok_haritasi(u, v)

    ortanca_icten = np.median(compute_divergence(flow)[YAPRAK])   # içe bakan yöntem yanılıyor
    sinirdan = green_check(flow, YAPRAK)["buyume_hizi_sinirdan"]   # sadece sınıra bakan yöntem
    assert abs(ortanca_icten - 2 * a) > 0.02
    assert np.isclose(sinirdan, 2 * a, rtol=1e-6)


def test_hatali_girdide_hata_verir():
    with pytest.raises(ValueError):
        green_check(ok_haritasi(np.zeros((H, W)), np.zeros((H, W))), np.zeros((H, W), bool))   # boş maske
    with pytest.raises(ValueError):
        compute_boundary_flux(ok_haritasi(np.zeros((H, W)), np.zeros((H, W))), np.ones((50, 50), bool))


if __name__ == "__main__":
    from pathlib import Path
    import sys

    import pytest

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    raise SystemExit(pytest.main([__file__, "-v"]))
