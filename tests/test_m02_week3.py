"""M02 Hafta 3: ışığa dayanıklı ön işleme, parlama giderme, kaba-ince hesap, zor senaryolar
ve ekip arayüzü (OpticalFlowEngineBase) uyum testleri.

Sorumlu: Ahmet Eren Aktaş
"""
import numpy as np
import pytest

from common.contracts import M02Output, RawFramePair
from m01.preprocessing import M01Config, M01Preprocessor
from m02.engines import FarnebackEngine, TVL1Engine
from m02.flow import (compute_flow, compute_flow_prealigned, estimate_affine_from_masks,
                      preprocess)
from m02.metrics import evaluate
from m02.procedural import rosette
from m02.scenarios import SCENARIOS, make_scenario_pairs
from m02.synth import GrowthParams, make_pair
from verification.m02_harness import evaluate_m02_engine_on_samples
from verification.synthetic_simulator import (SyntheticWarpParams, create_synthetic_rosette_base,
                                              generate_synthetic_pair)


@pytest.fixture(scope="module")
def plant():
    return rosette(256, 256, seed=7)


@pytest.mark.parametrize("mode", ["gray", "norm", "clahe"])
def test_preprocess_returns_uint8_gray(plant, mode):
    img, _, _ = plant
    out = preprocess(img, mode)
    assert out.dtype == np.uint8 and out.ndim == 2 and out.shape == img.shape[:2]


def test_norm_removes_global_brightness(plant):
    img, mask, _ = plant
    a = preprocess(img, "norm").astype(float)
    b = preprocess(np.clip(img * 1.2, 0, 255).astype(np.uint8), "norm").astype(float)
    assert np.abs(a - b)[mask].mean() < 6


def test_affine_from_masks_recovers_scale(plant):
    img, mask, bg = plant
    p = make_pair(img, mask, GrowthParams(scale=1.2), background=bg)
    W, ok = estimate_affine_from_masks(p.mask1, p.mask2)
    assert ok
    assert np.sqrt(abs(np.linalg.det(W[:, :2]))) == pytest.approx(1.2, abs=0.02)


def test_prealign_fixes_large_motion(plant):
    img, mask, bg = plant
    p = make_pair(img, mask, GrowthParams(scale=1.25, mode="nonuniform", seed=2), background=bg)
    direct = evaluate(compute_flow(p.frame1, p.frame2, "tvl1"), p)["epe"]
    pre = evaluate(compute_flow_prealigned(p.frame1, p.frame2, p.mask1, p.mask2, "tvl1"), p)["epe"]
    assert pre <= 1.25 and pre < direct


def test_prealign_does_not_hurt_zero_motion(plant):
    img, mask, bg = plant
    p = make_pair(img, mask, GrowthParams(scale=1.0), background=bg)
    fl = compute_flow_prealigned(p.frame1, p.frame2, p.mask1, p.mask2, "farneback")
    assert evaluate(fl, p)["epe"] < 0.2


@pytest.mark.parametrize("name", list(SCENARIOS))
def test_scenarios_build(name):
    pairs = make_scenario_pairs(name, n_plants=1, size=192)
    assert pairs and pairs[0].frame2.shape == pairs[0].frame1.shape


# --- Ekip arayüzü: M01 -> M02 (OpticalFlowEngineBase) -> T-VER-01 ---------------------

def _tver_samples():
    out = []
    for i, prm in enumerate([SyntheticWarpParams(alpha=0.025),
                             SyntheticWarpParams(alpha=0.05, rotation_deg=4.5, tilt_deg=4.5,
                                                 gamma=1.1)]):
        rgb, mask = create_synthetic_rosette_base(256, 256, seed=500 + i)
        out.append(generate_synthetic_pair(rgb, mask, params=prm, sample_id=f"aea{i}"))
    return out


@pytest.mark.parametrize("engine_cls", [FarnebackEngine, TVL1Engine])
def test_engine_contract_shapes(engine_cls):
    s = _tver_samples()[0]
    raw = RawFramePair(dataset_name="t", plant_id="p", img_t=s.img_t, img_t1=s.img_t1,
                       timestamp_t_hours=0.0, timestamp_t1_hours=2.0, expected_period_hours=2.0)
    m01 = M01Preprocessor(M01Config(enable_alignment=False)).process(raw)
    out = engine_cls().compute_flow(m01)
    assert isinstance(out, M02Output)
    assert out.displacement_px.shape == (*s.img_t.shape[:2], 2)
    assert out.velocity_field.shape == (*s.img_t.shape[:2], 3)
    assert 0.0 <= out.confidence_map.min() and out.confidence_map.max() <= 1.0
    assert np.allclose(out.velocity_field[..., :2], out.displacement_px / 2.0)


@pytest.mark.parametrize("engine_cls", [FarnebackEngine, TVL1Engine])
def test_engine_passes_tver01_epe_and_soil_gates(engine_cls):
    r = evaluate_m02_engine_on_samples(engine_cls(with_confidence=False), _tver_samples())
    assert r.passed_f02_combined_epe and r.passed_zero_soil_leakage


if __name__ == "__main__":
    from pathlib import Path
    import sys

    import pytest

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    raise SystemExit(pytest.main([__file__, "-v"]))
