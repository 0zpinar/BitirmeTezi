"""M03 KinematicAnalyzer (M01Output + M02Output -> M03Output) testleri.

Sorumlu: Sinan Kabak
"""

import numpy as np
import pytest

from common.contracts import M01Output, M02Output
from common.errors import WARN_LOW_CONFIDENCE, CorruptInputError, InvalidFrameError, PlantKinematicsError
from m03.analyzer import KinematicAnalyzer

H, W = 100, 100
y, x = np.mgrid[0:H, 0:W]
cx, cy = (W - 1) / 2, (H - 1) / 2


def sahte_girdiler(u, v, dt_hours=1.0, guven=None, gecerli=True):
    """Ortada 60x60'lık kare bir 'yaprak' ve verilen ok haritasıyla M01/M02 çıktıları üretir."""
    mask = np.zeros((H, W), np.uint8)
    mask[20:80, 20:80] = 1
    eroded = np.zeros((H, W), np.uint8)
    eroded[22:78, 22:78] = 1                                    # kenardan 2 px içeri (ADR-01)
    bos = np.zeros((H, W), np.float32)
    m01 = M01Output(dataset_name="test", plant_id="p1", norm_img_t=bos, norm_img_t1=bos,
                    mask_t=mask, mask_t1=mask, eroded_mask_t=eroded, dt_hours=dt_hours, is_valid=gecerli)
    flow = np.dstack([u, v]).astype(np.float32)
    m02 = M02Output(plant_id="p1", displacement_px=flow,
                    velocity_field=np.dstack([u, v, np.zeros_like(u)]).astype(np.float32) / dt_hours,
                    confidence_map=np.ones((H, W), np.float32) if guven is None else guven,
                    dt_hours=dt_hours)
    return m01, m02


def test_buyume_hizi_dogru_ozetlenir():
    a = 0.025                                                   # %2,5 büyüme -> 0,05
    out = KinematicAnalyzer().analyze(*sahte_girdiler(a * (x - cx), a * (y - cy)))
    assert np.isclose(out.mean_growth_rate, 2 * a, rtol=1e-3)
    assert out.divergence_2d.shape == (H, W) and out.divergence_2d.dtype == np.float32
    assert out.reliable_pixel_ratio > 0.8


def test_bitki_yer_degistirince_buyume_sayilmaz():
    # 26.11 toplantı notu: "Bitki yeri değiştirildiğinde model fark etsin"
    out = KinematicAnalyzer().analyze(*sahte_girdiler(np.full((H, W), 3.0), np.full((H, W), -2.0)))
    assert np.isclose(out.mean_growth_rate, 0.0, atol=1e-6)


def test_sonuc_saat_basina_cevrilir():
    a = 0.025
    out = KinematicAnalyzer().analyze(*sahte_girdiler(a * (x - cx), a * (y - cy), dt_hours=24.0))
    assert np.isclose(out.mean_growth_rate, 2 * a / 24.0, rtol=1e-3)


def test_curl_negatif_olmaz():
    a = 0.05
    out = KinematicAnalyzer().analyze(*sahte_girdiler(a * (y - cy), -a * (x - cx)))   # ters yöne dönme
    assert (out.curl_z >= 0).all()
    assert np.isclose(np.median(out.curl_z[30:70, 30:70]), 2 * a, rtol=1e-3)


def test_dusuk_guven_uyari_verir():
    a = 0.025
    guven = np.zeros((H, W), np.float32)
    guven[20:40, 20:80] = 1.0                                   # yaprağın sadece üçte birine güveniliyor
    out = KinematicAnalyzer().analyze(*sahte_girdiler(a * (x - cx), a * (y - cy), guven=guven))
    assert out.reliable_pixel_ratio < 0.5
    assert any(WARN_LOW_CONFIDENCE in w for w in out.warnings)


def test_gecersiz_kare_hata_verir():
    with pytest.raises(InvalidFrameError):
        KinematicAnalyzer().analyze(*sahte_girdiler(np.zeros((H, W)), np.zeros((H, W)), gecerli=False))


def test_nan_iceren_ok_haritasi_hata_verir():
    u = np.zeros((H, W))
    u[50, 50] = np.nan
    with pytest.raises(CorruptInputError):
        KinematicAnalyzer().analyze(*sahte_girdiler(u, np.zeros((H, W))))


def test_boyut_uyusmazligi_hata_verir():
    m01, m02 = sahte_girdiler(np.zeros((H, W)), np.zeros((H, W)))
    m02.displacement_px = m02.displacement_px[:90, :90]
    with pytest.raises(PlantKinematicsError):
        KinematicAnalyzer().analyze(m01, m02)


if __name__ == "__main__":
    from pathlib import Path
    import sys

    import pytest

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    raise SystemExit(pytest.main([__file__, "-v"]))
