"""M02 Hafta 8: bileşen deneyi (rapor Tablo 6.2) testleri. Sorumlu: Ahmet Eren Aktaş

Deneyin kendisi uzun sürer (scripts/m02_bilesen_deneyi.py); burada deney düzeninin rapora
uygun kurulduğu ve zincirin doğru bağlandığı küçük girdilerle sınanır.
"""
import numpy as np
import pytest

from m02.ablation import (ABLATION_CONFIGS, COMPONENT_NAMES, FULL, FULL_ROWS, REPORT_ROWS,
                          ablation_tests, build_ablation_benchmark, build_alarm_series,
                          drought_scales, failure_cases, make_engine, m01_from_pair,
                          pair_metrics, run_alarm_series, summary_markdown)
from m02.engines import FarnebackEngine, TVL1Engine
from m02.procedural import rosette
from m02.synth import GrowthParams, make_pair

SWITCHES = ("soil", "light", "fb", "prealign", "deglare", "bg_swap")


def _small_pair(seed=3, size=128, scale=1.05):
    img, mask, bg = rosette(size, size, seed=seed)
    return make_pair(img, mask, GrowthParams(scale=scale, mode="uniform", seed=seed), background=bg)


def test_report_rows_match_table_6_2():
    """Rapor Tablo 6.2: yöntem ve üç anahtar birebir; tablo dışı bileşenler kapalı."""
    expect = {
        "EXP-0": ("farneback", False, False, False),
        "ABL-1": ("tvl1", True, False, False),
        "ABL-2": ("tvl1", True, True, False),
        "ABL-3": ("tvl1", True, True, True),
    }
    assert list(REPORT_ROWS) == list(expect)
    for name, (method, soil, light, fb) in expect.items():
        cfg = REPORT_ROWS[name]
        assert (cfg["method"], cfg["soil"], cfg["light"], cfg["fb"]) == (method, soil, light, fb)
        assert not (cfg["prealign"] or cfg["deglare"] or cfg["bg_swap"])


def test_leave_one_out_rows_change_exactly_one_component():
    assert FULL_ROWS["TAM"] == FULL and all(FULL[k] for k in SWITCHES)
    for key, name in COMPONENT_NAMES.items():
        cfg = FULL_ROWS[f"TAM − {name}"]
        changed = {k for k in SWITCHES if cfg[k] != FULL[k]}
        # kaba-ince kapanınca toprak takası da kapanır (takas hizalamanın içinde çalışır)
        assert changed == ({"prealign", "bg_swap"} if key == "prealign" else {key})
        assert cfg["method"] == "tvl1"
    assert FULL_ROWS["TAM (Farnebäck)"] == dict(FULL, method="farneback")


def test_make_engine_maps_switches():
    e = make_engine(REPORT_ROWS["EXP-0"])
    assert isinstance(e, FarnebackEngine)
    assert (e.prep, e.deglare, e.prealign, e.with_confidence) == ("gray", False, False, False)
    e = make_engine(FULL)
    assert isinstance(e, TVL1Engine)
    assert (e.prep, e.deglare, e.prealign, e.with_confidence) == ("norm", True, True, True)
    assert e.flow_kw == {"bg_swap": True}
    # kaba-ince kapalıyken bg_swap düz akışa gitmemeli (compute_flow bu argümanı tanımaz)
    assert make_engine(FULL_ROWS["TAM − kaba-ince"]).flow_kw == {}


def test_soil_mask_neutralizes_only_soil():
    pair = _small_pair()
    raw = m01_from_pair(pair, soil=False)
    neu = m01_from_pair(pair, soil=True)
    soil = ~np.asarray(pair.mask1)
    far_soil = soil & (np.hypot(*np.gradient(pair.mask1.astype(float))) == 0)
    spread = lambda img: img[far_soil].std(axis=0).mean()        # kanal başına piksel saçılımı
    assert spread(neu.norm_img_t) < 0.25 * spread(raw.norm_img_t)
    inner = neu.eroded_mask_t > 0
    np.testing.assert_allclose(neu.norm_img_t[inner], raw.norm_img_t[inner], atol=0.05)


@pytest.mark.parametrize("name", ["EXP-0", "ABL-3", "TAM"])
def test_chain_runs_and_reports_metrics(name):
    pair = _small_pair()
    item = dict(scenario="temel", pair_id="t0", pair=pair, div_true=pair.div_gt, occluded=None)
    m = pair_metrics(ABLATION_CONFIGS[name], item)
    for k in ("epe", "growth_err_pct", "growth_abs_err_pct", "reliable_ratio", "t_m02_s"):
        assert np.isfinite(m[k]), k
    assert m["growth_true"] == pytest.approx(2 * 0.05, rel=0.05)   # düzgün büyüme: 2(s−1)
    assert m["epe"] < 1.0
    if not ABLATION_CONFIGS[name]["fb"]:
        # örtüşme maskesi kapalıyken güven haritası 1: M03 tüm daraltılmış yaprağı kullanır
        m01 = m01_from_pair(pair, soil=False)
        assert m["reliable_ratio"] == pytest.approx(m01.eroded_mask_t.sum() / m01.mask_t.sum())


def test_overlap_benchmark_masks():
    bench = build_ablation_benchmark(n_plants=1, size=160, scenarios=())
    (item,) = bench
    p, occ = item["pair"], item["occluded"]
    assert item["scenario"] == "ortusme"
    assert occ.any() and not (occ & ~p.mask1).any()      # kapanan noktalar bitki maskesinde
    # örtücü yaprak (gerçek büyümesi tanımsız: NaN) bitki maskesinin dışında kaldı
    assert np.isfinite(item["div_true"][p.mask1 & np.isfinite(item["div_true"])]).all()


def test_drought_series_and_ideal_alarm():
    s = drought_scales(9, 3)
    assert s[:3] == [1.05] * 3 and all(a > b for a, b in zip(s[3:6], s[4:7]))
    items = build_alarm_series(n_sets=1, days=7, onset=2, size=128)
    assert len(items) == 3 * 7
    rates, alarms = run_alarm_series(items, configs={})
    (ref,) = alarms
    assert ref["config"] == "Gerçek akış"
    assert ref["alarm_day"] is not None and ref["delay_days"] == 0
    assert ref["alarm_day"] > 2                            # stres başlamadan alarm yok


def test_tests_and_summary_tables():
    rng = np.random.default_rng(0)
    rows = []
    for i in range(6):
        for c in ABLATION_CONFIGS:
            g = float(rng.uniform(0, 20))
            rows.append(dict(scenario="temel", pair_id=f"p{i}", config=c, epe=0.3,
                             epe_border=0.4, growth_true=0.1, growth_est=0.1,
                             growth_err_pct=-g, growth_abs_err_pct=g, edge_growth_err_pct=-1.0,
                             reliable_ratio=0.8, t_m02_s=0.5))
    tests = ablation_tests(rows)
    assert {t["group"] for t in tests} == {"rapor merdiveni", "tam − bileşen"}
    assert len([t for t in tests if t["group"] == "rapor merdiveni"]) == 3
    md = summary_markdown(rows, {"cpu": "test"}, tests)
    for name in ABLATION_CONFIGS:
        assert f"| {name} |" in md
    assert "Başarısız örnekler" in md
    assert len(failure_cases(rows)) == sum(1 for r in rows if r["config"] == "TAM"
                                           and r["growth_abs_err_pct"] > 5)
