"""M02 Hafta 2: Farnebäck / TV-L1 ortak arayüzü, metrikler ve güvenilirlik haritası testleri.

Sorumlu: Ahmet Eren Aktaş
"""
import numpy as np
import pytest

from m02.flow import compute_flow, forward_backward_reliability
from m02.metrics import evaluate, fit_scale
from m02.procedural import rosette
from m02.synth import GrowthParams, make_pair


@pytest.fixture(scope="module")
def plant():
    return rosette(256, 256, seed=7)


def test_fit_scale_recovers_known_scale(plant):
    img, mask, bg = plant
    p = make_pair(img, mask, GrowthParams(scale=1.07, shake_px=(0.5, 0.5)), background=bg)
    assert fit_scale(p.flow_gt, mask) == pytest.approx(1.07, abs=1e-3)


@pytest.mark.parametrize("method", ["farneback", "tvl1"])
def test_methods_meet_f02_on_easy_pair(plant, method):
    img, mask, bg = plant
    p = make_pair(img, mask, GrowthParams(scale=1.03, seed=1), background=bg)
    fl = compute_flow(p.frame1, p.frame2, method)
    assert fl.shape == (*mask.shape, 2) and fl.dtype == np.float32
    assert evaluate(fl, p)["epe"] <= 1.25


def test_reliability_flags_occlusion():
    """Kare2'de bir bölge kapatılırsa (örtüşme taklidi) orası güvenilmez çıkmalı."""
    img, mask, bg = rosette(256, 256, seed=3)
    p = make_pair(img, mask, GrowthParams(scale=1.03), background=bg)
    f2 = p.frame2.copy()
    f2[100:140, 100:140] = (30, 160, 60)  # düz yeşil yama
    _, rel, _ = forward_backward_reliability(p.frame1, f2, "farneback")
    assert rel[110:130, 110:130].mean() < rel[mask].mean()


def test_bad_method_raises(plant):
    img, _, _ = plant
    with pytest.raises(ValueError):
        compute_flow(img, img, "raft")


if __name__ == "__main__":
    from pathlib import Path
    import sys

    import pytest

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    raise SystemExit(pytest.main([__file__, "-v"]))
