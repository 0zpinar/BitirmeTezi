"""M03 kinematik operatörleri (diverjans ve curl) için birim testleri.

Cevabı önceden bilinen sentetik ok haritalarıyla doğrulama (Rapor Bölüm 5.2, F03, T-03).
Sorumlu: Sinan Kabak
"""

import numpy as np
import pytest

from m03.kinematics import compute_curl, compute_divergence

H, W = 50, 50
y, x = np.mgrid[0:H, 0:W]
cx, cy = (W - 1) / 2, (H - 1) / 2


def ok_haritasi(u, v):
    """u ve v tablolarını ekibin formatına (HxWx2) çevirir."""
    return np.dstack([u, v])


def test_kayma_buyume_ve_donme_degildir():
    flow = ok_haritasi(np.ones((H, W)), np.zeros((H, W)))   # her şey 1 piksel sağa
    assert np.isclose(compute_divergence(flow).mean(), 0.0)
    assert np.isclose(compute_curl(flow).mean(), 0.0)


@pytest.mark.parametrize("a", [0.01, 0.025, 0.05])
def test_buyume_dogru_olculur(a):
    flow = ok_haritasi(a * (x - cx), a * (y - cy))          # merkezden dışarı büyüme
    assert np.isclose(compute_divergence(flow).mean(), 2 * a, rtol=1e-5)
    assert np.isclose(compute_curl(flow).mean(), 0.0, atol=1e-6)


def test_kuculme_negatif_cikar():
    a = -0.05                                               # yaprak küçülüyor / sarkıyor
    flow = ok_haritasi(a * (x - cx), a * (y - cy))
    assert compute_divergence(flow).mean() < 0


def test_donme_buyume_degildir_ama_curl_olculur():
    a = 0.05                                                # yaprak merkezi etrafında dönüyor
    flow = ok_haritasi(-a * (y - cy), a * (x - cx))
    assert np.isclose(compute_divergence(flow).mean(), 0.0, atol=1e-6)
    assert np.isclose(compute_curl(flow).mean(), 2 * a, rtol=1e-5)


def test_sonuc_saat_basina_cevrilir():
    a = 0.05                                                # 24 saatte %5 büyüme (mısır seti)
    flow = ok_haritasi(a * (x - cx), a * (y - cy))
    assert np.isclose(compute_divergence(flow, dt_hours=24.0).mean(), 2 * a / 24.0, rtol=1e-5)


def test_hatali_girdide_anlasilir_hata_verir():
    with pytest.raises(ValueError):
        compute_divergence(np.zeros((H, W)))                # HxWx2 değil
    with pytest.raises(ValueError):
        compute_divergence(np.zeros((H, W, 2)), dt_hours=0) # geçersiz süre



IC = (slice(12, -12), slice(12, -12))   # görüntü kenarından 12 px içerisi (yumuşatma kenarı etkiler)


@pytest.mark.parametrize("sigma", [1, 2, 4])
def test_yumusatma_dogrusal_buyumeyi_bozmaz(sigma):
    a = 0.025                                               # gürültüsüz %2,5 büyüme
    flow = ok_haritasi(a * (x - cx), a * (y - cy))
    assert np.isclose(compute_divergence(flow, sigma=sigma)[IC].mean(), 2 * a, rtol=1e-3)


def test_yumusatma_gurultuyu_azaltir():
    a = 0.025
    rng = np.random.default_rng(42)                         # her çalıştırmada aynı gürültü
    gurultu = rng.normal(0.0, 0.05, size=(H, W, 2))         # optik akış titremesi (~0,05 px)
    flow = ok_haritasi(a * (x - cx), a * (y - cy)) + gurultu
    ham = compute_divergence(flow)[IC]
    yumusak = compute_divergence(flow, sigma=2)[IC]
    assert yumusak.std() < ham.std() / 2                    # gürültü en az yarıya iner
    assert np.isclose(yumusak.mean(), 2 * a, rtol=0.05)     # ortalama doğru kalır


def test_negatif_sigma_hata_verir():
    with pytest.raises(ValueError):
        compute_divergence(np.zeros((H, W, 2)), sigma=-1)
        


if __name__ == "__main__":
    from pathlib import Path
    import sys

    import pytest

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    raise SystemExit(pytest.main([__file__, "-v"]))
