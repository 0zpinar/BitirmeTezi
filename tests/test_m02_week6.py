"""M02 Hafta 6: güvenilirlik haritası (sürekli güven, hareket sınırı, örtüşme senaryosu),
diverjans hatası ve adil karşılaştırma koşucusu.

Sorumlu: Ahmet Eren Aktaş
"""
import numpy as np
import pytest

from common.contracts import M01Output
from m02.compare import (LADDER, build_benchmark, method_tests, paired_test, run_comparison,
                         summary_markdown)
from m02.engines import FarnebackEngine, TVL1Engine
from m02.flow import RECOMMENDED, fb_consistency, measure_motion, motion_boundary, reliability_map
from m02.metrics import (divergence_error, mean_divergence_error, reliability_quality,
                         sparsification)
from m02.scenarios import make_overlap_pair


@pytest.fixture(scope="module")
def overlap():
    return make_overlap_pair(seed=6001, size=256)


def test_soft_confidence_agrees_with_binary_at_half():
    rng = np.random.default_rng(0)
    F = rng.normal(0, 2, (48, 48, 2)).astype(np.float32)
    B = (-F + rng.normal(0, 0.4, F.shape)).astype(np.float32)
    rel, _, _ = fb_consistency(F, B)
    soft = reliability_map(F, B, mode="soft")
    assert soft.min() >= 0 and soft.max() <= 1
    assert np.array_equal(soft >= 0.5, rel)          # M03 kuralı (C ≥ 0,5) aynı noktaları seçer
    assert np.array_equal(reliability_map(F, B, mode="binary"), rel.astype(np.float32))


def test_motion_boundary_flags_flow_jump_only():
    F = np.zeros((40, 40, 2), np.float32)
    F[:, 20:, 0] = 6.0                               # iki farklı hareketin sınırı
    mb = motion_boundary(F)
    assert mb[:, 19:21].all() and not mb[:, :17].any() and not mb[:, 24:].any()


def test_overlap_scenario_ground_truth(overlap):
    pair, occ, occluder = overlap
    assert occ.any() and not (occ & ~pair.mask1).any() and not (occ & occluder).any()
    assert 0.01 < occ.sum() / pair.mask1.sum() < 0.2


def test_reliability_map_catches_overlap(overlap):
    pair, occ, _ = overlap
    out = measure_motion(pair.frame1, pair.frame2, pair.mask1, pair.mask2, **RECOMMENDED)
    q = reliability_quality(out["flow"], out["reliable"].astype(np.float32), pair, occ)
    assert q["occ_recall"] > 0.5                     # kapanan noktaların çoğu güvenilmez
    assert q["false_alarm"] < 0.25
    assert q["epe_unreliable"] > q["epe_reliable"]   # güvenilmez noktalar gerçekten daha hatalı


def test_sparsification_oracle_is_zero_and_random_is_worse():
    rng = np.random.default_rng(1)
    e = rng.exponential(1.0, 5000)
    assert abs(sparsification(e, -e)[3]) < 1e-9      # güven = −hata -> kehanet
    assert sparsification(e, rng.random(5000))[3] > 0.2


def test_divergence_error_zero_for_true_flow(overlap):
    pair, _, _ = overlap
    assert divergence_error(pair.flow_gt, pair, smooth_sigma=0) < 1e-6
    assert mean_divergence_error(pair.flow_gt, pair, smooth_sigma=0) < 1e-6


@pytest.mark.parametrize("engine_cls", [FarnebackEngine, TVL1Engine])
def test_engine_soft_mode_contract(overlap, engine_cls):
    pair, _, _ = overlap
    to01 = lambda b: b[..., ::-1].astype(np.float32) / 255.0
    m01 = M01Output("synth", "p", to01(pair.frame1), to01(pair.frame2),
                    pair.mask1.astype(np.uint8), pair.mask2.astype(np.uint8),
                    pair.mask1.astype(np.uint8), 1.0)
    c = engine_cls(confidence_mode="soft", boundary_check=True).compute_flow(m01).confidence_map
    assert c.dtype == np.float32 and 0 <= c.min() and c.max() <= 1
    assert np.unique(c).size > 2                     # sürekli
    assert (c[~pair.mask1] == 0).all()


def test_comparison_runner_smoke():
    bench = build_benchmark(n_plants=1, size=160, scenarios=["temel"], with_overlap=True)
    cfgs = {f"{m}|{lv}": dict(method=m, **LADDER[lv]) for m in ("farneback", "tvl1")
            for lv in ("ham", "tam")}
    rows, rel_rows, machine = run_comparison(bench, cfgs, threads=1)
    assert len(rows) == len(bench) * len(cfgs)
    assert all(r["growth_err_pct"] < 100 for r in rows if r["config"].endswith("|tam"))
    assert {r["config"] for r in rows} == set(cfgs)
    assert machine["cv2_threads"] == 1 and rel_rows
    t = paired_test(rows, "farneback|ham", "tvl1|ham")
    assert t["n"] == len(bench)
    md = summary_markdown(rows, rel_rows, machine,
                          [x for x in method_tests(rows) if x["a"].split("|")[1] in ("ham", "tam")])
    assert "Eşleştirilmiş test" in md


if __name__ == "__main__":
    from pathlib import Path
    import sys

    import pytest

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    raise SystemExit(pytest.main([__file__, "-v"]))
