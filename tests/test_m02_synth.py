"""M02 Hafta 1: yapay büyüme üretecinin doğruluk testleri.

Üretecin "doğru cevabı" (gerçek akış ve diverjans) analitik değerlerle karşılaştırılır.
Sorumlu: Ahmet Eren Aktaş
"""
import cv2
import numpy as np
import pytest

from m02.procedural import rosette
from m02.synth import GrowthParams, load_pair, make_pair, save_pair


@pytest.fixture(scope="module")
def plant():
    return rosette(256, 256, seed=7)


def _inner(mask, px):
    k = 2 * px + 1
    return cv2.erode(mask.astype(np.uint8), np.ones((k, k), np.uint8)).astype(bool)


def test_gt_flow_reproduces_frame2(plant):
    """Kare2 gerçek akışla geri çekilince kare1 çıkmalı."""
    img, mask, bg = plant
    p = make_pair(img, mask, GrowthParams(scale=1.05, mode="nonuniform", rotation_deg=0.7),
                  background=bg)
    h, w = mask.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    back = cv2.remap(p.frame2, xx + p.flow_gt[..., 0], yy + p.flow_gt[..., 1], cv2.INTER_CUBIC)
    assert np.abs(back.astype(float) - p.frame1)[_inner(mask, 4)].mean() < 1.0


@pytest.mark.parametrize("s", [1.02, 1.05, 1.10])
def test_uniform_divergence_is_2_s_minus_1(plant, s):
    img, mask, bg = plant
    p = make_pair(img, mask, GrowthParams(scale=s), background=bg)
    assert np.nanmean(p.div_gt) == pytest.approx(2 * (s - 1), rel=1e-3)


def test_no_growth_means_zero_flow(plant):
    img, mask, bg = plant
    p = make_pair(img, mask, GrowthParams(scale=1.0), background=bg)
    assert np.abs(p.flow_gt).max() == 0
    assert np.abs(p.frame1.astype(int) - p.frame2.astype(int))[_inner(mask, 3)].mean() < 1


def test_background_flow_zero_and_shake_added(plant):
    img, mask, bg = plant
    p = make_pair(img, mask, GrowthParams(scale=1.05, shake_px=(0.7, -0.4)), background=bg)
    assert np.allclose(p.flow_gt[~mask], [0.7, -0.4])


def test_save_load_roundtrip(plant, tmp_path):
    img, mask, bg = plant
    p = make_pair(img, mask, GrowthParams(scale=1.05), background=bg)
    save_pair(tmp_path / "x.npz", p)
    q = load_pair(tmp_path / "x.npz")
    assert np.array_equal(p.flow_gt, q.flow_gt) and q.params["scale"] == 1.05


if __name__ == "__main__":
    from pathlib import Path
    import sys

    import pytest

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    raise SystemExit(pytest.main([__file__, "-v"]))
