"""M02 Hafta 5: tek giriş noktası (measure_motion), ADR-02 kare aralığı seçimi ve
ileri-geri kontrolün ortak fonksiyona taşınması; M02 motorlarının MVP köprüsünde çalışması.

Sorumlu: Ahmet Eren Aktaş
"""
import numpy as np
import pytest

from common.contracts import M01Output, M02Output
from m02.engines import FarnebackEngine, TVL1Engine
from m02.flow import (RECOMMENDED, compute_flow, fb_consistency,
                      forward_backward_reliability, measure_motion, select_frame_step)
from m02.metrics import evaluate
from m02.procedural import rosette
from m02.synth import GrowthParams, make_pair
from verification.mvp_pipeline import SceneFlow4DM02Adapter


@pytest.fixture(scope="module")
def pair():
    img, mask, bg = rosette(256, 256, seed=11)
    return make_pair(img, mask, GrowthParams(scale=1.04, mode="nonuniform", seed=3,
                                             noise_sigma=1.0), background=bg)


def _m01(pr, dt=2.0):
    to01 = lambda b: (b[..., ::-1].astype(np.float32) / 255.0)  # BGR uint8 -> RGB [0,1]
    return M01Output(dataset_name="synth", plant_id="p0", norm_img_t=to01(pr.frame1),
                     norm_img_t1=to01(pr.frame2), mask_t=pr.mask1.astype(np.uint8),
                     mask_t1=pr.mask2.astype(np.uint8),
                     eroded_mask_t=pr.mask1.astype(np.uint8), dt_hours=dt)


def test_fb_consistency_identity_and_inverse():
    h, w = 64, 64
    F = np.zeros((h, w, 2), np.float32)
    F[..., 0] = 2.0
    rel, err, thr = fb_consistency(F, -F)            # tam ters akış -> hata 0
    assert err[:, :60].max() < 1e-5 and rel[:, :60].all()
    assert not rel[:, -1].any()                       # kare dışına çıkan sütun güvenilmez
    rel2, err2, _ = fb_consistency(F, np.zeros_like(F))   # geri akış yok -> hata = |F| = 2
    assert np.allclose(err2, 2.0) and not rel2.any()


def test_forward_backward_wrapper_matches_core(pair):
    F, rel, err = forward_backward_reliability(pair.frame1, pair.frame2, "farneback")
    B = compute_flow(pair.frame2, pair.frame1, "farneback")
    rel2, err2, _ = fb_consistency(F, B)
    assert np.array_equal(rel, rel2) and np.allclose(err, err2)


def test_measure_motion_recommended_meets_targets(pair):
    out = measure_motion(pair.frame1, pair.frame2, pair.mask1, pair.mask2, **RECOMMENDED)
    assert set(out) >= {"flow", "reliable", "fb_error", "reliable_frac", "low_confidence", "seconds"}
    assert out["flow"].shape == pair.frame1.shape[:2] + (2,)
    r = evaluate(out["flow"], pair, out["reliable"])
    assert r["epe"] <= 1.25                     # F02
    assert out["seconds"] <= 2.0                # Q01 (256x256 çift)
    assert out["reliable_frac"] > 0.5 and not out["low_confidence"]


def test_select_frame_step_picks_motion_in_1_4_px():
    img, mask, bg = rosette(256, 256, seed=21)
    frames, masks = [img], [mask]
    for k in range(1, 9):                       # her adımda yaprak %1 daha büyür
        pr = make_pair(img, mask, GrowthParams(scale=1 + 0.01 * k, seed=k), background=bg)
        frames.append(pr.frame2)
        masks.append(pr.mask2)
    step, motions = select_frame_step(frames, masks, lo=1.0, hi=4.0, max_step=8)
    assert 1.0 <= motions[step] <= 4.0
    assert all(motions[k] < 1.0 or motions[k] > 4.0 for k in motions if k > step)


@pytest.mark.parametrize("engine_cls", [FarnebackEngine, TVL1Engine])
def test_engine_inside_mvp_adapter_keeps_contract(pair, engine_cls):
    """5. hafta MVP köprüsü (SceneFlow4DM02Adapter) M02 motorlarını sözleşmeye uygun taşır."""
    m01 = _m01(pair)
    out = SceneFlow4DM02Adapter(base_engine=engine_cls()).compute_flow(m01)
    assert isinstance(out, M02Output)
    assert out.displacement_px.shape == pair.flow_gt.shape
    assert out.confidence_map.min() >= 0.0 and out.confidence_map.max() <= 1.0
    soil = ~pair.mask1
    assert np.abs(out.displacement_px[soil]).max() == 0.0       # ADR-01
    assert np.allclose(out.velocity_field[..., :2], out.displacement_px / m01.dt_hours)
    assert evaluate(out.displacement_px, pair)["epe"] <= 1.25


if __name__ == "__main__":
    from pathlib import Path
    import sys

    import pytest

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    raise SystemExit(pytest.main([__file__, "-v"]))
