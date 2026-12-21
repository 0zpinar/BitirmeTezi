"""M02 Hafta 9: gerçek veride deneme (src/m02/realdata.py) testleri. Sorumlu: Ahmet Eren Aktaş

Gerçek veri seti testte indirilmez: standart şemada (rgb_XXXX.png, mask_XXXX.png,
timestamps.csv) küçük bir yapay dizi yazılır ve değerlendirme zinciri onun üzerinde sınanır.
"""
import csv

import cv2
import numpy as np
import pytest

from m02.ablation import FULL
from m02.procedural import rosette
from m02.realdata import (find_plants, photometric_error, real_summary_markdown, run_real,
                          splat_mask)
from m02.synth import GrowthParams, make_pair


def _write_sequence(d, seed=7, n=3, size=160, s=1.04):
    d.mkdir(parents=True)
    img, mask, bg = rosette(size, size, seed=seed)
    frames = [(img, mask)]
    for k in range(1, n):
        p = make_pair(img, mask, GrowthParams(scale=s ** k, mode="uniform", seed=seed), background=bg)
        frames.append((p.frame2, p.mask2))
    with open(d / "timestamps.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["frame_id", "timestamp_iso", "elapsed_hours", "condition"])
        for i, (im, m) in enumerate(frames):
            cv2.imwrite(str(d / f"rgb_{i:04d}.png"), im)
            cv2.imwrite(str(d / f"mask_{i:04d}.png"), (m > 0).astype(np.uint8) * 255)
            w.writerow([f"{i:04d}", f"t+{4 * i}h", f"{4.0 * i:.6f}", "control"])
    return d


def test_splat_mask_identity_and_shift():
    m = np.zeros((40, 40), bool)
    m[10:20, 10:20] = True
    zero = np.zeros((40, 40, 2), np.float32)
    assert (splat_mask(m, zero) == m).all()
    shift = zero.copy()
    shift[..., 0] = 5
    assert (splat_mask(m, shift) == np.roll(m, 5, axis=1)).all()


def test_photometric_error_zero_flow_matches_reference():
    rng = np.random.default_rng(0)
    a = rng.uniform(0, 1, (32, 32, 3)).astype(np.float32)
    region = np.ones((32, 32), bool)
    e_flow, e_zero = photometric_error(a, a, np.zeros((32, 32, 2), np.float32), region)
    assert e_flow == pytest.approx(e_zero) and e_zero == pytest.approx(0, abs=1e-6)


def test_run_real_on_standard_schema(tmp_path):
    _write_sequence(tmp_path / "p01")
    plants = find_plants(tmp_path)
    assert [p.name for p in plants] == ["p01"]
    cfg = {"TAM": FULL}
    rows, skipped, machine = run_real(plants, configs=cfg, dataset="test")
    assert not skipped and len(rows) == 2
    for r in rows:
        assert r["dt_hours"] == pytest.approx(4.0)
        assert r["iou_flow"] > r["iou_zero"]                 # akış maskeyi doğru yere taşıyor
        assert r["photo_err"] < r["photo_err_zero"]
        # düzgün büyüme: alan ve M03 büyüme hızı ~ 2·ln(1,04)/4 saat
        assert r["g_area"] == pytest.approx(2 * np.log(1.04) / 4, rel=0.25)
        assert r["g_m03"] == pytest.approx(2 * 0.04 / 4, rel=0.25)
    md = real_summary_markdown(rows, skipped, machine, configs=("TAM",), title="TEST")
    assert "| TAM |" in md and "Başarısız" in md


def test_pairs_without_labels_are_skipped(tmp_path):
    d = _write_sequence(tmp_path / "p01", n=2)
    (d / "mask_0001.png").unlink()
    rows, skipped, _ = run_real(find_plants(tmp_path), configs={}, dataset="test")
    assert rows == [] and skipped and "etiket" in skipped[0]["reason"]
