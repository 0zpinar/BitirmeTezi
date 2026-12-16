"""M03 büyüme hesabı doğruluk testleri (Rapor 8.1: Ahmet Eren, M03'ün doğruluk testlerini yazar).

Sinan'ın birim testleri fonksiyonların doğru çalıştığını gösterir; bu dosya ise M03'ün
CEVABI BİLİNEN durumlarda büyüme hızını ne kadar doğru bulduğunu ölçer (F03: hata ≤ %5).

Kullanılan veri: M02'nin yapay büyüme üreteci (m02.synth) — her pikselin gerçek kayması ve
gerçek diverjansı bilinir. Hepsi sabit tohumlu, internet ve veri seti gerektirmez.

İki test bilinen bir açığı belgeler (pytest.mark.xfail, strict=True). Açık kapatıldığında
test "XPASS" olur ve strict olduğu için kırmızıya döner: o zaman işaret kaldırılmalıdır.

Sorumlu: Ahmet Eren Aktaş
"""
from dataclasses import replace

import cv2
import numpy as np
import pytest

from common.contracts import M01Output, M02Output
from m01.preprocessing import neutralize_background_for_flow
from m02.engines import TVL1Engine
from m02.procedural import rosette
from m02.synth import GrowthParams, make_pair
from m03.analyzer import KinematicAnalyzer
from m03.kinematics import green_check

H = W = 256
F03_LIMIT_PCT = 5.0


# ---------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------
def _pair(seed, scale=1.04, mode="uniform"):
    img, mask, bg = rosette(H, W, seed=seed)
    return make_pair(img, mask, GrowthParams(scale=scale, mode=mode, seed=seed), background=bg)


def _m01(pair, dt=1.0):
    to01 = lambda b: b[..., ::-1].astype(np.float32) / 255.0        # BGR uint8 -> RGB [0,1]
    eroded = cv2.erode(pair.mask1.astype(np.uint8), np.ones((5, 5), np.uint8))  # ADR-01: 2 px
    return M01Output("sentetik", "p", to01(pair.frame1), to01(pair.frame2),
                     pair.mask1.astype(np.uint8), pair.mask2.astype(np.uint8), eroded, dt)


def _m02(flow, dt=1.0, confidence=None):
    flow = np.asarray(flow, np.float32)
    conf = np.ones(flow.shape[:2], np.float32) if confidence is None else confidence
    vel = np.dstack([flow / dt, np.zeros(flow.shape[:2], np.float32)])
    return M02Output("p", flow, vel, conf, dt)


def _true_rate(pair, m01, dt):
    """Gerçek büyüme hızı: M03'ün baktığı bölgede (2 px daraltılmış yaprak) gerçek diverjansın
    ortancası; M03 de özet olarak ortanca kullanır."""
    region = (m01.eroded_mask_t > 0) & np.isfinite(pair.div_gt)
    return float(np.median(pair.div_gt[region])) / dt


def _err_pct(est, true):
    return 100.0 * (est - true) / true


def _grid():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float64)
    return xx - (W - 1) / 2, yy - (H - 1) / 2


# ---------------------------------------------------------------------------
# 1) M03 tek başına: gerçek akış verildiğinde
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("scale", [1.01, 1.02, 1.05])
@pytest.mark.parametrize("dt", [0.25, 1.0, 4.0])
def test_uniform_growth_rate_matches_theory(scale, dt):
    """Düzgün büyümede div = 2(s−1)/Δt. M03 bunu %1 içinde bulmalı."""
    pair = _pair(41, scale=scale)
    m01 = _m01(pair, dt)
    out = KinematicAnalyzer().analyze(m01, _m02(pair.flow_gt, dt))
    expected = 2 * (scale - 1) / dt
    assert abs(_err_pct(out.mean_growth_rate, expected)) < 1.0


def test_growth_rate_scales_inversely_with_dt():
    """Aynı kayma, iki kat uzun sürede olduysa saatlik büyüme hızı yarıya iner."""
    pair = _pair(42)
    a = KinematicAnalyzer().analyze(_m01(pair, 1.0), _m02(pair.flow_gt, 1.0)).mean_growth_rate
    b = KinematicAnalyzer().analyze(_m01(pair, 2.0), _m02(pair.flow_gt, 2.0)).mean_growth_rate
    assert b == pytest.approx(a / 2, rel=1e-6)


def test_rigid_translation_gives_no_growth():
    """Bitki büyümeden kayarsa (kamera/saksı kayması) büyüme ve dönme ~0 olmalı."""
    pair = _pair(43)
    flow = np.zeros((H, W, 2))
    flow[..., 0], flow[..., 1] = 3.0, -2.0
    out = KinematicAnalyzer().analyze(_m01(pair), _m02(flow))
    assert abs(out.mean_growth_rate) < 1e-6
    assert np.abs(out.curl_z[_m01(pair).eroded_mask_t > 0]).max() < 1e-6


def test_rigid_rotation_gives_curl_not_growth():
    """θ kadar dönmede gerçek değerler: div = 2(cos θ − 1) (~0), |curl| = 2 sin θ."""
    pair = _pair(44)
    m01 = _m01(pair)
    x, y = _grid()
    th = np.deg2rad(2.0)
    flow = np.stack([np.cos(th) * x - np.sin(th) * y - x,
                     np.sin(th) * x + np.cos(th) * y - y], -1)
    out = KinematicAnalyzer().analyze(m01, _m02(flow))
    assert out.mean_growth_rate == pytest.approx(2 * (np.cos(th) - 1), abs=1e-4)
    curl = np.median(out.curl_z[m01.eroded_mask_t > 0])
    assert curl == pytest.approx(2 * np.sin(th), rel=1e-3)


def test_flow_noise_does_not_create_fake_growth():
    """Büyümesiz harekete 0,2 px gürültü eklense bile sahte büyüme, %4'lük gerçek büyümenin
    (0,08 sa⁻¹) yirmide birinden küçük kalmalı."""
    pair = _pair(45)
    rng = np.random.default_rng(0)
    flow = np.zeros((H, W, 2))
    flow[..., 0] = 1.5
    flow += rng.normal(0, 0.2, flow.shape) * pair.mask1[..., None]
    out = KinematicAnalyzer().analyze(_m01(pair), _m02(flow))
    assert abs(out.mean_growth_rate) < 0.08 / 20


@pytest.mark.parametrize("mode", ["uniform", "nonuniform"])
def test_green_consistency_on_true_flow(mode):
    """Green teoremi: yaprak içindeki toplam büyüme = sınırdan çıkan akış (hedef uyum ≥ 0,95)."""
    for seed in (46, 47, 48):
        pair = _pair(seed, mode=mode)
        assert green_check(pair.flow_gt, pair.mask1)["uyum"] >= 0.95


def test_low_confidence_region_is_excluded_and_warned():
    """M02 yaprağın %60'ına güvenmiyorsa: uyarı verilmeli, ama güvenilir kalan yerden büyüme
    hızı yine doğru bulunmalı (güvensiz bölgedeki bozuk akış sonucu etkilememeli)."""
    pair = _pair(49)
    m01 = _m01(pair)
    flow = pair.flow_gt.copy()
    conf = np.ones((H, W), np.float32)
    ys, xs = np.nonzero(pair.mask1)
    cut = np.percentile(xs, 60)
    bad = pair.mask1 & (np.arange(W)[None, :] < cut)
    conf[bad] = 0.0
    flow[bad] += np.random.default_rng(1).normal(0, 3.0, (int(bad.sum()), 2))   # çöp akış
    out = KinematicAnalyzer().analyze(m01, _m02(flow, confidence=conf))
    assert out.reliable_pixel_ratio < 0.5
    assert any("güvenilir piksel oranı" in w for w in out.warnings)
    assert abs(_err_pct(out.mean_growth_rate, 0.08)) < 2.0


# ---------------------------------------------------------------------------
# 2) Bilinen açıklar (xfail, strict): kapatıldığında testler kendiliğinden haber verir
# ---------------------------------------------------------------------------
@pytest.mark.xfail(strict=True, reason=(
    "Bilinen açık (M03): sigma=2 yumuşatma yaprak kenarında topraktaki sıfır akışı da "
    "ortalamaya katıyor; kenardan 2–5 px'lik bantta büyüme gerçek akışla bile ~%37 düşük "
    "çıkıyor. Düzgün olmayan büyümede bu yüzden hata 6 bitkide %3–8 (en kötü %7,9). Öneri: maskeli "
    "(normalize) yumuşatma: G*(u·m) / G*(m). Prototipte ortalama hata %5,4 -> %2,2'ye indi."))
def test_nonuniform_growth_within_f03_on_true_flow():
    errs = []
    for seed in range(40, 46):
        pair = _pair(seed, mode="nonuniform")
        m01 = _m01(pair)
        out = KinematicAnalyzer().analyze(m01, _m02(pair.flow_gt))
        errs.append(abs(_err_pct(out.mean_growth_rate, _true_rate(pair, m01, 1.0))))
    assert max(errs) <= F03_LIMIT_PCT, f"hatalar %: {np.round(errs, 1)}"


@pytest.mark.xfail(strict=True, reason=(
    "Bilinen açık (M02 -> M03 zinciri): ince rozet yapraklarında TV-L1 akışı yaprak kenarında "
    "büyümeyi küçük ölçüyor; M01'in arka plan nötrlemesiyle bile 4 bitkide zincir "
    "hatası %6–21 (hep eksik yönde). Hafta 7 M02 işi: kenar bandında diverjans yanlılığını gidermek."))
def test_chain_m01_m02_m03_within_f03():
    errs = []
    for seed in (40, 41, 42, 43):
        pair = _pair(seed, mode="nonuniform")
        m01 = _m01(pair)
        m01n = replace(m01,
                       norm_img_t=neutralize_background_for_flow(m01.norm_img_t, m01.mask_t),
                       norm_img_t1=neutralize_background_for_flow(m01.norm_img_t1, m01.mask_t1))
        out = KinematicAnalyzer().analyze(m01n, TVL1Engine().compute_flow(m01n))
        errs.append(abs(_err_pct(out.mean_growth_rate, _true_rate(pair, m01, 1.0))))
    assert max(errs) <= F03_LIMIT_PCT, f"hatalar %: {np.round(errs, 1)}"
