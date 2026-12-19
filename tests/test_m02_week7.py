"""M02 Hafta 7: kaba-ince akışta toprak takası (bg_swap).

Sorun: Kaba hizalamada kare2 afinle çekilince durağan toprak da çekilir ve artık akışta
"büzülüyormuş" gibi görünür; bu sahte hareket yaprak kenarına sızar ve büyüme (diverjans)
eksik ölçülür (M03 doğruluk testlerindeki zincir açığı).
Çözüm: çekilmiş kare2'de, iki karede de bitki olmayan yerlere kare1'in toprağı (kare2'nin
ışığına uydurulmuş) konur.

Sorumlu: Ahmet Eren Aktaş
"""
import numpy as np
import pytest

from m02.engines import TVL1Engine
from m02.flow import RECOMMENDED, _match_lighting, compute_flow_prealigned, measure_motion
from m02.metrics import evaluate, mean_divergence_error
from m02.scenarios import make_scenario_pairs


def _run(pairs, **kw):
    epe, growth = [], []
    for p in pairs:
        F = compute_flow_prealigned(p.frame1, p.frame2, p.mask1, p.mask2, "tvl1",
                                    prep="norm", deglare=True, **kw)
        F[~p.mask1] = 0
        epe.append(evaluate(F, p)["epe"])
        growth.append(mean_divergence_error(F, p))
    return float(np.mean(epe)), float(np.mean(growth))


@pytest.fixture(scope="module")
def base_pairs():
    return make_scenario_pairs("temel", n_plants=2, seed0=31000, size=256)


def test_bg_swap_reduces_growth_underestimate(base_pairs):
    epe0, g0 = _run(base_pairs, bg_swap=False)
    epe1, g1 = _run(base_pairs, bg_swap=True)
    assert g1 < 0.7 * g0, f"büyüme hızı hatası %{g0:.1f} -> %{g1:.1f}"
    assert epe1 <= epe0


def test_bg_swap_is_robust_to_lighting_change():
    """Kare1'in toprağı ham konsaydı ışık değişiminde yaprak kenarında dikiş oluşurdu
    (denemede EPE 0,14 -> 0,90 px). Işık uydurmayla bozulmamalı."""
    pairs = make_scenario_pairs("isik_global", n_plants=2, seed0=31500, size=256)
    epe0, g0 = _run(pairs, bg_swap=False)
    epe1, g1 = _run(pairs, bg_swap=True)
    assert epe1 <= epe0 * 1.05
    assert g1 <= g0


def test_match_lighting_transfers_global_gain():
    rng = np.random.default_rng(0)
    f1 = rng.integers(60, 160, (64, 64, 3)).astype(np.uint8)
    f2 = np.clip(f1.astype(np.float32) * 1.3, 0, 255).astype(np.uint8)
    m = np.zeros((64, 64), bool)
    m[24:40, 24:40] = True
    out = _match_lighting(f1, f2, m, m)
    soil = ~m
    assert np.abs(out[soil].astype(int) - f2[soil].astype(int)).mean() < 2.0


def test_zero_motion_stays_zero_with_bg_swap(base_pairs):
    p = base_pairs[0]
    F = compute_flow_prealigned(p.frame1, p.frame1, p.mask1, p.mask1, "tvl1",
                                prep="norm", deglare=True, bg_swap=True)
    assert np.abs(F[p.mask1]).mean() < 0.05


def test_recommended_and_engine_use_bg_swap(base_pairs):
    p = base_pairs[0]
    assert RECOMMENDED["bg_swap"] is True
    out = measure_motion(p.frame1, p.frame2, p.mask1, p.mask2, **RECOMMENDED)
    assert evaluate(out["flow"], p)["epe"] <= 1.25
    # Ekip sözleşmesinde seçenek olarak: TVL1Engine(bg_swap=True); varsayılan değişmedi.
    assert TVL1Engine(bg_swap=True).flow_kw["bg_swap"] is True
    assert "bg_swap" not in TVL1Engine().flow_kw


def test_measure_motion_without_prealign_ignores_swap_options(base_pairs):
    p = base_pairs[0]
    out = measure_motion(p.frame1, p.frame2, p.mask1, p.mask2,
                         **{**RECOMMENDED, "prealign": False})
    assert out["flow"].shape == p.frame1.shape[:2] + (2,)
