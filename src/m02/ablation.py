"""M02 Hafta 8: Bileşen deneyi (rapor Bölüm 6.2, Tablo 6.2: EXP-0, ABL-1..3).

Sorumlu: Ahmet Eren Aktaş

Rapor 8.1: Ahmet Eren'in ikinci görevi "Deneyler: yöntem karşılaştırması, bileşen deneyi
(EXP-0, ABL-1..3), farklı veri setlerinde deneme, sonuç tabloları".

Bu deney ne ölçer?
  Her satır, M01 -> M02 -> M03 zincirinin TAMAMI çalıştırılarak, cevabı bilinen yapay
  çiftlerde ölçülür (her pikselin gerçek kayması ve gerçek büyümesi biliniyor). Sonuç,
  M03'ün raporladığı büyüme hızının gerçeğe göre hatasıdır (F03: ≤ %5); ayrıca M02'nin
  kayma hatası (F02: EPE ≤ 1,25 px) ve süre (Q01: ≤ 2 sn) ölçülür.

Satırlar iki blokta:
  A) Rapor satırları (Tablo 6.2 birebir). Tablodaki dört anahtar dışındaki her şey kapalı ve
     sabit tutulur:
       EXP-0  Farnebäck, toprak maskesi / ışık dengeleme / örtüşme maskesi kapalı
       ABL-1  TV-L1 + toprak maskesi
       ABL-2  + ışık dengeleme
       ABL-3  + örtüşme maskesi (ileri-geri tutarlılık)  -> raporda "tam sistem"
  B) M02'nin bugünkü tam hali (ABL-3 + Hafta 3–7'de eklenen kaba-ince hizalama, parlama
     giderme, toprak takası) ve ondan TEK bileşen çıkarılmış satırlar ("tam − X"). Böylece
     her bileşenin katkısı, diğer her şey sabitken ayrı ayrı görülür (rapor 6.2: "parçaları
     tek tek açıp kapatacağız; diğer her şey sabit kalacak").

Anahtarların koddaki karşılığı:
  toprak maskesi  : M01 neutralize_background_for_flow (toprak dokusu akıştan önce nötrlenir)
  ışık dengeleme  : M02 prep="norm" (yerel kontrast normalizasyonu, σ=12)
  örtüşme maskesi : M02 ileri-geri tutarlılık güven haritası; M03 güvenilmez noktaları atar
  kaba-ince       : M02 maske tabanlı afin ön hizalama (prealign)
  parlama giderme : M02 deglare (V ≥ 230, S ≤ 60 pikseller doldurulur)
  toprak takası   : M02 bg_swap (Hafta 7; yalnızca kaba-ince açıkken anlamlı)

Adil deney kuralları (rapor 6.1, Hafta 6 ile aynı): ayar için hiç kullanılmamış tohumlar
(20000+), tüm satırlar aynı çiftleri görür, tek iş parçacığı, ısınma koşusu, satır sırası her
çiftte karıştırılır, eşleştirilmiş Wilcoxon + bootstrap %95 GA (Holm düzeltmesi).

Ek olarak ABL-3'ün "erken tespit" sütunu için küçük bir yapay zaman serisi deneyi vardır
(run_alarm_series): kuraklıktaki bitkinin büyümesi bilinen bir günde yavaşlar; Sinan'ın
stres_alarmi fonksiyonu her satırın ölçtüğü büyüme hızlarıyla çalıştırılır ve alarmın,
gerçek büyüme hızlarıyla verilecek alarma göre kaç gün geciktiği ölçülür. (Renk alarmına
göre erken tespit süresi ve F1, gerçek veride Sinan'ın görevidir; bu deney yalnızca
bileşenlerin alarma etkisini gösterir.)
"""
from __future__ import annotations

import inspect
import time
from dataclasses import replace

import cv2
import numpy as np

from common.contracts import M01Output
from m01.preprocessing import neutralize_background_for_flow
from m02.compare import _holm, machine_info, paired_test
from m02.engines import FarnebackEngine, TVL1Engine
from m02.metrics import evaluate
from m02.procedural import rosette
from m02.scenarios import _shadow, make_overlap_pair, make_scenario_pairs
from m02.synth import GrowthParams, make_pair
from m03.analyzer import KinematicAnalyzer
from m03.kinematics import compute_divergence
from m03.stres import stres_alarmi

F02_EPE_PX = 1.25
F03_GROWTH_PCT = 5.0
Q01_SECONDS = 2.0

# Her yapılandırma: yöntem + 6 anahtar. Tablo sütun adları rapordaki gibi.
_OFF = dict(soil=False, light=False, fb=False, prealign=False, deglare=False, bg_swap=False)
REPORT_ROWS = {
    "EXP-0": dict(method="farneback", **_OFF),
    "ABL-1": dict(method="tvl1", **{**_OFF, "soil": True}),
    "ABL-2": dict(method="tvl1", **{**_OFF, "soil": True, "light": True}),
    "ABL-3": dict(method="tvl1", **{**_OFF, "soil": True, "light": True, "fb": True}),
}
FULL = dict(method="tvl1", soil=True, light=True, fb=True, prealign=True, deglare=True,
            bg_swap=True)
COMPONENT_NAMES = {
    "soil": "toprak maskesi",
    "light": "ışık dengeleme",
    "fb": "örtüşme maskesi",
    "prealign": "kaba-ince",
    "deglare": "parlama giderme",
    "bg_swap": "toprak takası",
}


def _leave_one_out():
    rows = {"TAM": dict(FULL)}
    for key, name in COMPONENT_NAMES.items():
        cfg = dict(FULL, **{key: False})
        if key == "prealign":
            cfg["bg_swap"] = False      # toprak takası kaba hizalamanın içinde çalışır
        rows[f"TAM − {name}"] = cfg
    rows["TAM (Farnebäck)"] = dict(FULL, method="farneback")
    return rows


FULL_ROWS = _leave_one_out()
ABLATION_CONFIGS = {**REPORT_ROWS, **FULL_ROWS}
# Zaman serisi (erken tespit) deneyinde koşturulan satırlar: rapor satırları + tam sistem ve
# alarmı en çok etkilemesi beklenen iki çıkarma (her gün ışık değiştiği için ışık dengeleme)
ALARM_CONFIG_NAMES = ("EXP-0", "ABL-1", "ABL-2", "ABL-3", "TAM", "TAM − ışık dengeleme",
                      "TAM − örtüşme maskesi")

# Senaryolar: rapor 6.2'nin "ne ölçülecek" sütunu + 6.3 hata türleri
ABLATION_SCENARIOS = ("temel", "isik_global", "golge", "parlama", "buyuk_hareket")
HELD_OUT_SEED0 = 20000


# ---------------------------------------------------------------------------
# Zincir: M01 -> M02 -> M03
# ---------------------------------------------------------------------------
def make_engine(cfg):
    """Yapılandırmadan M02 motoru."""
    cls = TVL1Engine if cfg["method"] == "tvl1" else FarnebackEngine
    kw = dict(prep="norm" if cfg["light"] else "gray", deglare=cfg["deglare"],
              prealign=cfg["prealign"], with_confidence=cfg["fb"])
    if cfg["prealign"] and cfg["bg_swap"]:
        kw["bg_swap"] = True
    return cls(**kw)


def m01_from_pair(pair, soil, dt=1.0, mask1=None, mask2=None):
    """Yapay çiftten M01 çıktısı (M01'in sözleşmesiyle aynı biçim).

    soil=True: M01'in toprak nötrleme adımı (neutralize_background_for_flow) uygulanır.
    """
    m1 = pair.mask1 if mask1 is None else mask1
    m2 = pair.mask2 if mask2 is None else mask2
    to01 = lambda b: b[..., ::-1].astype(np.float32) / 255.0      # BGR uint8 -> RGB [0,1]
    a, b = to01(pair.frame1), to01(pair.frame2)
    m1u, m2u = m1.astype(np.uint8), m2.astype(np.uint8)
    if soil:
        a = neutralize_background_for_flow(a, m1u)
        b = neutralize_background_for_flow(b, m2u)
    eroded = cv2.erode(m1u, np.ones((5, 5), np.uint8))           # ADR-01: 2 px
    return M01Output("sentetik", "p", a, b, m1u, m2u, eroded, dt)


def true_growth_rate(div_true, m01, dt=1.0):
    """M03'ün baktığı bölgedeki (2 px daraltılmış yaprak) gerçek diverjansın ortancası."""
    region = (m01.eroded_mask_t > 0) & np.isfinite(div_true)
    return float(np.median(div_true[region])) / dt


def edge_band(mask, width=6):
    """Yaprak kenarından en fazla `width` px içerideki bant (toprağın etkisi burada)."""
    dist = cv2.distanceTransform(mask.astype(np.uint8), cv2.DIST_L2, 3)
    return (dist > 0) & (dist <= width)


def m03_masked_smoothing():
    """Kullanılan M03 sürümünde maskeli yumuşatma (PR #11) var mı?"""
    return "mask" in inspect.signature(compute_divergence).parameters


def run_chain(cfg, pair, div_true, analyzer=None, dt=1.0):
    """Tek çift, tek yapılandırma. Döner: (M02Output, M03Output, M01Output, süre_sn)."""
    analyzer = analyzer or KinematicAnalyzer()
    m01 = m01_from_pair(pair, cfg["soil"], dt)
    engine = make_engine(cfg)
    t0 = time.perf_counter()
    m02 = engine.compute_flow(m01)
    t = time.perf_counter() - t0
    m03 = analyzer.analyze(m01, m02)
    return m02, m03, m01, t


def pair_metrics(cfg, item, analyzer=None):
    pair = item["pair"]
    div_true = item["div_true"]
    m02, m03, m01, t = run_chain(cfg, pair, div_true, analyzer)
    true_rate = true_growth_rate(div_true, m01)
    est = m03.mean_growth_rate
    used = (m01.eroded_mask_t > 0) & (m02.confidence_map >= 0.5)

    band = edge_band(pair.mask1) & (m01.eroded_mask_t > 0)
    band_true = band & np.isfinite(div_true)
    band_used = band_true & used
    if band_used.sum() > 20:
        b_est = float(np.median(m03.divergence_2d[band_used]))
        b_true = float(np.median(div_true[band_true]))
        edge_err = 100.0 * (b_est - b_true) / b_true
    else:
        edge_err = np.nan

    ev = evaluate(m02.displacement_px, pair)
    out = dict(
        epe=ev["epe"], epe_border=ev["epe_border"],
        growth_true=true_rate, growth_est=est,
        growth_err_pct=100.0 * (est - true_rate) / true_rate if true_rate > 0 else np.nan,
        edge_growth_err_pct=edge_err,
        reliable_ratio=m03.reliable_pixel_ratio,
        t_m02_s=t,
    )
    occ = item.get("occluded")
    if occ is not None:
        region = occ & (m01.eroded_mask_t > 0)
        out["occ_used_frac"] = float(used[region].mean()) if region.any() else np.nan
        e = np.linalg.norm(m02.displacement_px - pair.flow_gt, axis=-1)
        out["epe_occluded"] = float(e[occ].mean()) if occ.any() else np.nan
    out["growth_abs_err_pct"] = abs(out["growth_err_pct"])
    return out


# ---------------------------------------------------------------------------
# Test kümesi
# ---------------------------------------------------------------------------
def build_ablation_benchmark(n_plants=6, size=320, seed0=HELD_OUT_SEED0,
                             scenarios=ABLATION_SCENARIOS, with_overlap=True):
    """Ayar için hiç kullanılmamış tohumlardan sabit test kümesi.

    Örtüşme senaryosunda M01 maskesi gerçekte olduğu gibi bitki ∪ örtücü yapraktır.
    Örtücü yaprak yalnızca kayar (gerçek büyümesi 0); gerçek büyüme haritasında bu yüzden 0
    yazılır. Kapanan yaprak noktaları (occluded) ise akışın doğru olamayacağı yerlerdir.
    """
    bench = []
    for si, name in enumerate(scenarios):
        for j, p in enumerate(make_scenario_pairs(name, n_plants=n_plants,
                                                  seed0=seed0 + 100 * si, size=size)):
            bench.append(dict(scenario=name, pair_id=f"{name}_{j}", pair=p,
                              div_true=p.div_gt, occluded=None))
    if with_overlap:
        for j in range(n_plants):
            p, occ, occluder = make_overlap_pair(seed=seed0 + 5000 + j, size=size)
            # Örtücü yaprak komşu saksıdaki bitkinin yaprağıdır: M01'in bu bitki için verdiği
            # maske onu içermez (kare1'de ve kare2'de örtücünün kapladığı yer maskeden çıkar).
            # Örtücünün altında kalan (kare2'de kapanan) yaprak noktaları maskede kalır; akış
            # orada doğru olamaz ve örtüşme maskesinin bu noktaları ayıklaması beklenir.
            d = p.flow_gt[occluder].mean(0)                     # örtücünün ötelemesi
            M = np.float32([[1, 0, d[0]], [0, 1, d[1]]])
            occ2 = cv2.warpAffine(occluder.astype(np.uint8), M, occluder.shape[::-1],
                                  flags=cv2.INTER_NEAREST).astype(bool)
            pm = replace(p, mask1=p.mask1 & ~occluder, mask2=p.mask2 & ~occ2)
            bench.append(dict(scenario="ortusme", pair_id=f"ortusme_{j}", pair=pm,
                              div_true=p.div_gt, occluded=occ & pm.mask1))
    return bench


def run_ablation(bench, configs=None, threads=1, order_seed=0, warmup=True, progress=None):
    configs = ABLATION_CONFIGS if configs is None else configs
    analyzer = KinematicAnalyzer()
    old = cv2.getNumThreads()
    cv2.setNumThreads(int(threads))
    try:
        names = list(configs)
        if warmup and bench:
            for n in names:
                run_chain(configs[n], bench[0]["pair"], bench[0]["div_true"], analyzer)
        rng = np.random.default_rng(order_seed)
        rows = []
        for bi, item in enumerate(bench):
            for n in rng.permutation(names):
                m = pair_metrics(configs[n], item, analyzer)
                rows.append(dict(scenario=item["scenario"], pair_id=item["pair_id"],
                                 config=str(n), **m))
            if progress:
                progress(bi + 1, len(bench))
        return rows, machine_info(threads)
    finally:
        cv2.setNumThreads(old)


# ---------------------------------------------------------------------------
# Erken tespit: yapay kuraklık zaman serisi
# ---------------------------------------------------------------------------
CONTROL_SCALE = 1.05


def drought_scales(days, onset, drop=0.006, floor=1.005):
    """Gün gün ölçek: onset gününe kadar kontrolle aynı, sonra her gün biraz daha yavaş."""
    s = []
    for d in range(days):
        s.append(CONTROL_SCALE if d < onset else max(floor, CONTROL_SCALE - drop * (d - onset + 1)))
    return s


def _day_corruption(rng):
    """O günün ışık koşulu: aynı odadaki tüm bitkiler aynı ışığı görür."""
    kind = rng.choice(["yok", "isik", "golge"])
    gain = float(rng.choice([0.85, 1.15])) if kind == "isik" else 1.0
    shadow_seed = int(rng.integers(1e9))
    return kind, gain, shadow_seed


def _apply_corruption(frame, corr):
    kind, gain, shadow_seed = corr
    if kind == "isik":
        return np.clip(frame.astype(np.float32) * gain, 0, 255).astype(np.uint8)
    if kind == "golge":
        return _shadow(frame, np.random.default_rng(shadow_seed))
    return frame


def build_alarm_series(n_sets=8, days=9, onset=3, size=256, seed0=30000):
    """Her set: bir kuraklık bitkisi (S), iki sulanan kontrol bitkisi (K1, K2).

    S–K1 karşılaştırması alarm gecikmesini, K2–K1 karşılaştırması yanlış alarmı ölçer.
    Döner: list[dict(set, plant, day, pair, div_true)]
    """
    items = []
    for si in range(n_sets):
        rng = np.random.default_rng(seed0 + si)
        corr = [_day_corruption(rng) for _ in range(days)]
        scales = {"S": drought_scales(days, onset), "K1": [CONTROL_SCALE] * days,
                  "K2": [CONTROL_SCALE] * days}
        for pi, plant in enumerate(("S", "K1", "K2")):
            pseed = seed0 + 1000 * (si + 1) + pi
            prng = np.random.default_rng(pseed)
            img, mask, bg = rosette(size, size, seed=pseed, texture=float(prng.uniform(0.3, 1.0)))
            for d in range(days):
                p = GrowthParams(scale=scales[plant][d], mode="nonuniform",
                                 seed=int(prng.integers(1e9)), noise_sigma=1.5)
                pr = make_pair(img, mask, p, background=bg)
                pr = replace(pr, frame2=_apply_corruption(pr.frame2, corr[d]))
                items.append(dict(set=si, plant=plant, day=d, pair=pr, div_true=pr.div_gt))
    return items


def run_alarm_series(items, configs, threads=1, esik=0.15, ust_uste=2, progress=None):
    """Her yapılandırma için her bitkinin gün gün M03 büyüme hızı ve alarm günleri.

    Döner: (rate_rows, alarm_rows). alarm_rows'ta "Gerçek akış" satırı, gerçek büyüme
    hızlarıyla verilen alarmdır (en iyi ölçümün vereceği alarm, gecikme 0).
    """
    analyzer = KinematicAnalyzer()
    old = cv2.getNumThreads()
    cv2.setNumThreads(int(threads))
    try:
        rate_rows = []
        for ii, it in enumerate(items):
            m01 = m01_from_pair(it["pair"], soil=False)
            rate_rows.append(dict(config="Gerçek akış", set=it["set"], plant=it["plant"],
                                  day=it["day"], rate=true_growth_rate(it["div_true"], m01)))
            for n, cfg in configs.items():
                _, m03, _, _ = run_chain(cfg, it["pair"], it["div_true"], analyzer)
                rate_rows.append(dict(config=n, set=it["set"], plant=it["plant"], day=it["day"],
                                      rate=m03.mean_growth_rate))
            if progress:
                progress(ii + 1, len(items))
    finally:
        cv2.setNumThreads(old)

    series = {}
    for r in rate_rows:
        series.setdefault((r["config"], r["set"], r["plant"]), {})[r["day"]] = r["rate"]
    get = lambda c, s, p: np.array([series[(c, s, p)][d] for d in sorted(series[(c, s, p)])])
    sets = sorted({r["set"] for r in rate_rows})
    alarm_rows = []
    for c in ["Gerçek akış", *configs]:
        for s in sets:
            ref = stres_alarmi(get("Gerçek akış", s, "S"), get("Gerçek akış", s, "K1"), esik, ust_uste)
            a = stres_alarmi(get(c, s, "S"), get(c, s, "K1"), esik, ust_uste)
            fa = stres_alarmi(get(c, s, "K2"), get(c, s, "K1"), esik, ust_uste)
            alarm_rows.append(dict(config=c, set=s, alarm_day=a, ideal_alarm_day=ref,
                                   delay_days=(a - ref) if (a is not None and ref is not None) else None,
                                   false_alarm=fa is not None, false_alarm_day=fa))
    return rate_rows, alarm_rows


# ---------------------------------------------------------------------------
# İstatistik ve özet tablo
# ---------------------------------------------------------------------------
def ablation_tests(rows, metric="growth_abs_err_pct"):
    """Rapor merdiveninde ardışık adımlar ve TAM'a karşı tek bileşen çıkarma. Holm düzeltmeli.

    Fark = sonraki − önceki (merdiven) veya (TAM − X) − TAM. Negatif: bileşen hatayı azaltıyor
    (merdivende) / çıkarılınca hata artıyor ise pozitif.
    """
    present = {r["config"] for r in rows}
    out = []
    ladder = [c for c in REPORT_ROWS if c in present]
    lt = [paired_test(rows, a, b, metric) for a, b in zip(ladder, ladder[1:])]
    for t, p in zip(lt, _holm([t["p"] for t in lt]) if lt else []):
        out.append(dict(t, group="rapor merdiveni", p_holm=float(p)))
    loo = [c for c in FULL_ROWS if c != "TAM" and c in present]
    if "TAM" in present and loo:
        tt = [paired_test(rows, "TAM", c, metric) for c in loo]
        for t, p in zip(tt, _holm([t["p"] for t in tt])):
            out.append(dict(t, group="tam − bileşen", p_holm=float(p)))
    return out


def _onoff(v):
    return "Açık" if v else "Kapalı"


def _fmt(v, nd=1):
    return "—" if v is None or not np.isfinite(v) else f"{v:.{nd}f}"


def _ci(vals, n_boot=2000, seed=0):
    v = np.asarray([x for x in vals if np.isfinite(x)], float)
    if v.size < 2:
        return np.nan, np.nan
    b = v[np.random.default_rng(seed).integers(0, v.size, (n_boot, v.size))].mean(1)
    return float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def failure_cases(rows, config="TAM"):
    """F02 veya F03 hedefini tutturamayan çiftler (gizlenmeden raporlanır)."""
    bad = []
    for r in rows:
        if r["config"] != config:
            continue
        why = []
        if r["growth_abs_err_pct"] > F03_GROWTH_PCT:
            why.append(f"büyüme hatası %{r['growth_err_pct']:+.1f}")
        if r["epe"] > F02_EPE_PX:
            why.append(f"EPE {r['epe']:.2f} px")
        if why:
            bad.append(dict(pair_id=r["pair_id"], scenario=r["scenario"], reason=", ".join(why)))
    return bad


def summary_markdown(rows, machine, tests, alarm_rows=None, configs=None):
    configs = ABLATION_CONFIGS if configs is None else configs
    present = [c for c in configs if any(r["config"] == c for r in rows)]
    scen = list(dict.fromkeys(r["scenario"] for r in rows))
    n_pairs = len({r["pair_id"] for r in rows})
    by = {c: [r for r in rows if r["config"] == c] for c in present}
    col = lambda c, k: [r[k] for r in by[c] if k in r]
    mean = lambda c, k: float(np.nanmean(col(c, k))) if col(c, k) else np.nan

    L = ["# M02 Hafta 8 – Bileşen deneyi (Tablo 6.2)", "",
         f"Çift sayısı: {n_pairs} (ayar için kullanılmamış tohumlar, {len(scen)} senaryo: "
         f"{', '.join(scen)}). Her satır M01 → M02 → M03 zincirinin tamamıyla ölçüldü.",
         "M03 maskeli yumuşatma (PR #11): " + ("VAR" if m03_masked_smoothing() else "YOK (main)") + ".",
         "Bilgisayar: " + ", ".join(f"{k}={v}" for k, v in machine.items()), ""]

    def table(title, names, note):
        T = [f"## {title}", "", *note, "",
             "| Deney | Yöntem | Toprak maskesi | Işık dengeleme | Örtüşme maskesi | Kaba-ince | Parlama | Toprak takası "
             "| Büyüme hızı hatası %: ort. [%95 GA] / ortanca | F03'ü geçen çift | Kenar bandı hatası % | Örtüşmede hatalı nokta kullanımı | EPE px | M02 süresi ort / p95 sn |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for c in names:
            if c not in by:
                continue
            cfg = configs[c]
            g = col(c, "growth_abs_err_pct")
            lo, hi = _ci(g)
            ok = sum(1 for x in g if x <= F03_GROWTH_PCT)
            t = col(c, "t_m02_s")
            occ = [r["occ_used_frac"] for r in by[c] if "occ_used_frac" in r]
            T.append(
                f"| {c} | {'TV-L1' if cfg['method'] == 'tvl1' else 'Farnebäck'} | {_onoff(cfg['soil'])} | "
                f"{_onoff(cfg['light'])} | {_onoff(cfg['fb'])} | {_onoff(cfg['prealign'])} | "
                f"{_onoff(cfg['deglare'])} | {_onoff(cfg['bg_swap'] and cfg['prealign'])} | "
                f"{np.nanmean(g):.1f} [{_fmt(lo)}, {_fmt(hi)}] / {np.nanmedian(g):.1f} | {ok}/{len(g)} | "
                f"{mean(c, 'edge_growth_err_pct'):+.1f} | "
                f"{'%' + format(100 * np.nanmean(occ), '.0f') if occ else '—'} | "
                f"{mean(c, 'epe'):.3f} | {np.mean(t):.2f} / {np.percentile(t, 95):.2f} |")
        return T

    L += table("1. Rapor satırları (Tablo 6.2 birebir)", list(REPORT_ROWS), [
        "Tablodaki dört anahtar dışındaki her şey kapalı. Büyüme hızı hatası: M03'ün verdiği büyüme hızının",
        "gerçeğe göre mutlak hatası (F03 ≤ %5). Kenar bandı hatası: yaprak kenarından 6 px içerideki bantta",
        "işaretli hata (negatif = eksik ölçüm; toprağın yaprağı 'tutması' burada görülür). Örtüşmede hatalı nokta",
        "kullanımı: örtüşen yaprağın altında kalan (akışın doğru olamayacağı) noktaların M03'e girme oranı."])
    L += [""]
    L += table("2. M02'nin tam hali ve tek bileşen çıkarma", list(FULL_ROWS), [
        "TAM = ABL-3 + kaba-ince hizalama + parlama giderme + toprak takası (M02'nin önerilen ayarı).",
        "Her 'TAM − X' satırı tam sistemden yalnızca X'i kapatır (kaba-ince kapanınca toprak takası da kapanır)."])

    L += ["", "## 3. Senaryo bazında büyüme hızı hatası (%, ortalama mutlak)", "",
          "| Senaryo | " + " | ".join(present) + " |", "|---|" + "---|" * len(present)]
    for s in scen:
        cells = []
        for c in present:
            v = [r["growth_abs_err_pct"] for r in by[c] if r["scenario"] == s]
            cells.append(_fmt(float(np.nanmean(v))) if v else "—")
        L.append(f"| {s} | " + " | ".join(cells) + " |")

    L += ["", "## 4. Senaryo bazında EPE (px)", "",
          "| Senaryo | " + " | ".join(present) + " |", "|---|" + "---|" * len(present)]
    for s in scen:
        cells = []
        for c in present:
            v = [r["epe"] for r in by[c] if r["scenario"] == s]
            cells.append(_fmt(float(np.nanmean(v)), 2) if v else "—")
        L.append(f"| {s} | " + " | ".join(cells) + " |")

    if tests:
        L += ["", "## 5. Eşleştirilmiş testler (büyüme hızı hatası, mutlak %)", "",
              "Fark = ikinci − birinci (aynı çiftler). Merdivende negatif: eklenen bileşen hatayı azaltıyor.",
              "'TAM − X' satırlarında pozitif: X çıkarılınca hata artıyor, yani X'in katkısı var.",
              "p: Wilcoxon işaretli sıra testi, her grup içinde Holm düzeltmeli.", "",
              "| Grup | Karşılaştırma | n | Ortalama fark (puan) | %95 GA | p (Holm) |",
              "|---|---|---|---|---|---|"]
        for t in tests:
            L.append(f"| {t['group']} | {t['a']} → {t['b']} | {t['n']} | {t['mean_diff']:+.2f} | "
                     f"[{t['ci_lo']:+.2f}, {t['ci_hi']:+.2f}] | {t['p_holm']:.3g} |")

    if alarm_rows:
        L += ["", "## 6. Erken tespit (yapay kuraklık serisi)", "",
              "Kuraklıktaki bitkinin büyümesi bilinen bir günden sonra yavaşlar; her gün ışık koşulu değişir",
              "(aynı odadaki bitkiler için aynı). Sinan'ın stres_alarmi (eşik %15, 2 gün üst üste) her satırın",
              "ölçtüğü büyüme hızlarıyla çalıştırıldı. Gecikme: gerçek büyüme hızlarıyla verilen alarma göre",
              "kaç gün sonra alarm verildiği (0 = en iyi ölçüm kadar erken). Yanlış alarm: iki sulanan kontrol",
              "bitkisi karşılaştırıldığında alarm verilen set oranı.", "",
              "| Satır | Alarm veren set | Ortalama gecikme (gün) | En iyi ölçümden önce alarm | Kaçırılan | Yanlış alarm |",
              "|---|---|---|---|---|---|"]
        names = list(dict.fromkeys(r["config"] for r in alarm_rows))
        for c in names:
            rs = [r for r in alarm_rows if r["config"] == c]
            d = [r["delay_days"] for r in rs if r["delay_days"] is not None]
            early = sum(1 for x in d if x < 0)
            missed = sum(1 for r in rs if r["alarm_day"] is None)
            fa = sum(1 for r in rs if r["false_alarm"])
            L.append(f"| {c} | {len(rs) - missed}/{len(rs)} | {_fmt(np.mean(d) if d else np.nan, 2)} | "
                     f"{early} | {missed} | {fa}/{len(rs)} |")
        L += ["", "Not: 'en iyi ölçümden önce alarm', büyüme gerçekte henüz eşiğin altına inmeden ölçüm",
              "hatasıyla verilen alarmdır; erken görünse de şansa bağlıdır (yanlış alarmla aynı kaynaktan gelir)."]

    bad = failure_cases(rows)
    L += ["", "## 7. Başarısız örnekler (TAM satırı, gizlenmeden)", ""]
    if bad:
        L += ["| Çift | Senaryo | Neden |", "|---|---|---|"]
        L += [f"| {b['pair_id']} | {b['scenario']} | {b['reason']} |" for b in bad]
    else:
        L.append("Yok: TAM satırı tüm çiftlerde F02 ve F03 hedeflerini tuttu.")
    return "\n".join(L) + "\n"
