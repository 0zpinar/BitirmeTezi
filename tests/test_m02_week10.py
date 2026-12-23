"""M02 Hafta 10: beklenmedik girdide M02'nin davranışı (Q02, final savunma). Sorumlu: Ahmet Eren Aktaş

Rapor 8.3, 10. hafta: "Beklenmedik girdide sistemin davranışını açıklama". M02 çökmemeli;
boyut uyuşmazlığı ve NaN için kodlu, anlaşılır hata vermeli; anlamsız karede (siyah, düz) ise
güveni 0 yapıp M03'ün "düşük güven" uyarısını tetiklemeli.
"""
import numpy as np
import pytest

from common.contracts import M01Output
from common.errors import ERR_RESOLUTION_MISMATCH, CorruptInputError, PlantKinematicsError
from m02.engines import FarnebackEngine, TVL1Engine
from m03.analyzer import KinematicAnalyzer

H = W = 96
ENGINES = [lambda: TVL1Engine(bg_swap=True), lambda: FarnebackEngine()]


def _m01(a, b, m1, m2):
    return M01Output("test", "p", a, b, m1, m2, m1, 1.0)


def _inputs():
    rng = np.random.default_rng(0)
    img = rng.uniform(0, 1, (H, W, 3)).astype(np.float32)
    m = np.zeros((H, W), np.uint8)
    m[30:70, 30:70] = 1
    return img, m


@pytest.mark.parametrize("make", ENGINES)
def test_resolution_mismatch_raises_coded_error(make):
    img, m = _inputs()
    with pytest.raises(PlantKinematicsError) as e:
        make().compute_flow(_m01(img, img[:80], m, m[:80]))
    assert e.value.code == ERR_RESOLUTION_MISMATCH and "96x96" in e.value.message


@pytest.mark.parametrize("make", ENGINES)
def test_nan_image_raises_corrupt_input(make):
    img, m = _inputs()
    bad = img.copy()
    bad[0, 0, 0] = np.nan
    with pytest.raises(CorruptInputError):
        make().compute_flow(_m01(img, bad, m, m))


@pytest.mark.parametrize("make", ENGINES)
@pytest.mark.parametrize("kind", ["siyah", "duz"])
def test_textureless_frame_gives_zero_confidence_and_m03_warning(make, kind):
    img, m = _inputs()
    flat = np.zeros_like(img) if kind == "siyah" else np.full_like(img, 0.4)
    m01 = _m01(img, flat, m, m)
    out = make().compute_flow(m01)
    assert np.isfinite(out.displacement_px).all()
    assert out.confidence_map.max() == 0.0
    m03 = KinematicAnalyzer().analyze(m01, out)
    assert any("WARN_LOW_CONFIDENCE" in w for w in m03.warnings)


@pytest.mark.parametrize("make", ENGINES)
def test_empty_mask_does_not_crash(make):
    img, m = _inputs()
    z = np.zeros_like(m)
    out = make().compute_flow(_m01(img, img, z, z))
    assert np.isfinite(out.displacement_px).all() and out.confidence_map.max() == 0.0


def test_normal_input_still_reliable():
    img, m = _inputs()
    out = TVL1Engine(bg_swap=True).compute_flow(_m01(img, img, m, m))
    assert out.confidence_map[m > 0].mean() > 0.9
