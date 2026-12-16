"""M02 Hafta 6: Farnebäck / TV-L1 adil karşılaştırması ve güvenilirlik haritası deneyi.

Sorumlu: Ahmet Eren Aktaş

Rapor 8.2 (6–7. hafta) kilometre taşı: "Yöntemler aynı veri ve bilgisayarda adil
karşılaştırılıyor mu?" Bunun için:

1. Aynı veri: tüm yapılandırmalar aynı çiftleri görür. Çiftler ayar için HİÇ
   kullanılmamış tohumlardan (9000+) üretilir (ayar: 100–102, senaryolar: 5000+).
2. Aynı bilgisayar ve koşul: tek süreç, sabit iş parçacığı sayısı
   (cv2.setNumThreads), ölçümden önce ısınma koşusu, yapılandırmaların sırası her
   çiftte karıştırılır (ilk/son çalışan avantajı olmasın), bilgisayar bilgisi kaydedilir.
3. Aynı ön işleme hakkı: her bileşen (norm, parlama giderme, kaba hizalama) İKİ
   yönteme de ayrı ayrı verilir. Böylece "TV-L1 + her şey" ile "çıplak Farnebäck"
   karşılaştırılmaz; fark yöntemden mi bileşenden mi geliyor ayrılabilir.
4. Aynı ölçüm kodu: EPE, büyüme hatası, diverjans hatası (M03 formülü), süre.
5. Eşleştirilmiş istatistik: aynı çiftler üzerinde Wilcoxon işaretli sıra testi +
   bootstrap %95 güven aralığı (Holm düzeltmesi).
"""
from __future__ import annotations

import os
import platform
import time

import cv2
import numpy as np

from dataclasses import replace

from m02.flow import compute_flow, compute_flow_prealigned, reliability_map
from m02.metrics import divergence_error, evaluate, mean_divergence_error, reliability_quality
from m02.scenarios import SCENARIOS, make_overlap_pair, make_scenario_pairs

# Bileşen merdiveni: her basamak bir öncekine tek bileşen ekler.
LADDER = {
    "ham": dict(prep="gray", deglare=False, prealign=False),
    "+norm": dict(prep="norm", deglare=False, prealign=False),
    "+norm+parlama": dict(prep="norm", deglare=True, prealign=False),
    "tam": dict(prep="norm", deglare=True, prealign=True),
}
METHODS = ("farneback", "tvl1")
CONFIGS = {f"{m}|{k}": dict(method=m, **v) for m in METHODS for k, v in LADDER.items()}

# Güvenilirlik haritası türleri (aynı F, B'den hesaplanır; ek akış maliyeti yok)
REL_VARIANTS = {
    "ikili": dict(mode="binary", boundary=False),
    "surekli": dict(mode="soft", boundary=False),
    "ikili+sinir": dict(mode="binary", boundary=True),
    "surekli+sinir": dict(mode="soft", boundary=True),
}

HELD_OUT_SEED0 = 9000


def build_benchmark(n_plants=6, seed0=HELD_OUT_SEED0, size=320, scenarios=None,
                    with_overlap=True):
    """Ayar için kullanılmamış tohumlardan sabit test kümesi. Döner: list[dict]."""
    bench = []
    names = list(SCENARIOS) if scenarios is None else list(scenarios)
    for si, name in enumerate(names):
        pairs = make_scenario_pairs(name, n_plants=n_plants, seed0=seed0 + 100 * si, size=size)
        for j, p in enumerate(pairs):
            bench.append(dict(scenario=name, pair_id=f"{name}_{j}", pair=p, occluded=None,
                              growth_pair=p))
    if with_overlap:
        for j in range(n_plants):
            p, occ, occluder = make_overlap_pair(seed=seed0 + 5000 + j, size=size)
            # Büyüme yalnızca bitkide ölçülür: örtücü yaprağın ötelemesi büyüme değildir.
            gp = replace(p, mask1=p.mask1 & ~occluder)
            bench.append(dict(scenario="ortusme", pair_id=f"ortusme_{j}", pair=p, occluded=occ,
                              growth_pair=gp))
    return bench


def _flow(cfg, a, b, ma, mb):
    kw = dict(prep=cfg["prep"], deglare=cfg["deglare"])
    if cfg["prealign"]:
        return compute_flow_prealigned(a, b, ma, mb, cfg["method"], **kw)
    return compute_flow(a, b, cfg["method"], **kw)


def run_config_on_pair(cfg, pair):
    """İleri akış (süresi ölçülür) + geri akış. Döner: F, B, ileri_süre_sn, toplam_süre_sn."""
    t0 = time.perf_counter()
    F = _flow(cfg, pair.frame1, pair.frame2, pair.mask1, pair.mask2)
    t1 = time.perf_counter()
    B = _flow(cfg, pair.frame2, pair.frame1, pair.mask2, pair.mask1)
    t2 = time.perf_counter()
    return F, B, t1 - t0, t2 - t0


def machine_info(threads):
    return {
        "platform": platform.platform(),
        "processor": platform.processor() or platform.machine(),
        "cpu_count": os.cpu_count(),
        "cv2_threads": threads,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "opencv": cv2.__version__,
    }


def run_comparison(bench, configs=None, threads=1, order_seed=0, warmup=True, progress=None):
    """Tüm yapılandırmaları tüm çiftlerde koşturur.

    Döner: (rows, rel_rows, machine)
      rows    : her (çift, yapılandırma) için EPE, büyüme/diverjans hatası, süre
      rel_rows: her (çift, yöntem|tam, güven türü) için güvenilirlik kalitesi
    """
    configs = CONFIGS if configs is None else configs
    old_threads = cv2.getNumThreads()
    cv2.setNumThreads(int(threads))
    try:
        names = list(configs)
        if warmup and bench:
            p0 = bench[0]["pair"]
            for n in names:              # TV-L1 nesnesi oluşturma, önbellek vb. ölçüme girmesin
                run_config_on_pair(configs[n], p0)
        rng = np.random.default_rng(order_seed)
        rows, rel_rows = [], []
        for bi, item in enumerate(bench):
            pair = item["pair"]
            for n in rng.permutation(names):
                cfg = configs[n]
                F, B, t_fwd, t_tot = run_config_on_pair(cfg, pair)
                conf = reliability_map(F, B, mode="binary")
                ev = evaluate(F, pair, conf >= 0.5)
                gp = item["growth_pair"]
                gv_all = evaluate(F, gp)
                gv_rel = evaluate(F, gp, conf >= 0.5)
                rows.append(dict(
                    scenario=item["scenario"], pair_id=item["pair_id"], config=n,
                    method=cfg["method"], level=n.split("|", 1)[1],
                    epe=ev["epe"], epe_border=ev["epe_border"], epe_interior=ev["epe_interior"],
                    growth_err_pct=gv_all["growth_err_pct"],
                    growth_err_rel_pct=gv_rel["growth_err_pct"],
                    div_err_pct=divergence_error(F, gp),
                    mean_div_err_pct=mean_divergence_error(F, gp),
                    reliable_frac=ev["reliable_frac"], t_flow_s=t_fwd, t_total_s=t_tot,
                ))
                if n.endswith("|tam"):
                    for vn, vkw in REL_VARIANTS.items():
                        C = reliability_map(F, B, **vkw)
                        q = reliability_quality(F, C, pair, item["occluded"])
                        rel_rows.append(dict(scenario=item["scenario"], pair_id=item["pair_id"],
                                             method=cfg["method"], variant=vn, **q))
            if progress:
                progress(bi + 1, len(bench))
        return rows, rel_rows, machine_info(threads)
    finally:
        cv2.setNumThreads(old_threads)


# ---------------------------------------------------------------------------
# İstatistik ve özet
# ---------------------------------------------------------------------------
def _holm(pvals):
    p = np.asarray(pvals, float)
    order = np.argsort(p)
    adj = np.empty_like(p)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(p) - rank) * p[i]))
        adj[i] = running
    return adj


def paired_test(rows, cfg_a, cfg_b, metric="epe", n_boot=2000, seed=0):
    """Aynı çiftlerde cfg_b − cfg_a farkı: ortalama, bootstrap %95 GA, Wilcoxon p."""
    from scipy.stats import wilcoxon

    a = {r["pair_id"]: r[metric] for r in rows if r["config"] == cfg_a}
    b = {r["pair_id"]: r[metric] for r in rows if r["config"] == cfg_b}
    ids = sorted(set(a) & set(b))
    d = np.array([b[i] - a[i] for i in ids], float)
    d = d[np.isfinite(d)]
    if d.size < 2:
        return dict(a=cfg_a, b=cfg_b, metric=metric, n=int(d.size), mean_diff=float("nan"),
                    ci_lo=float("nan"), ci_hi=float("nan"), p=float("nan"))
    rng = np.random.default_rng(seed)
    boots = d[rng.integers(0, d.size, (n_boot, d.size))].mean(1)
    p = float(wilcoxon(d).pvalue) if np.any(d != 0) else 1.0
    return dict(a=cfg_a, b=cfg_b, metric=metric, n=int(d.size), mean_diff=float(d.mean()),
                ci_lo=float(np.percentile(boots, 2.5)), ci_hi=float(np.percentile(boots, 97.5)),
                p=p)


def method_tests(rows, metrics=("epe", "growth_err_pct", "mean_div_err_pct", "div_err_pct")):
    """Her merdiven basamağında TV-L1 − Farnebäck (aynı bileşenler). Holm düzeltmeli."""
    out = []
    for metric in metrics:
        tests = [paired_test(rows, f"farneback|{lv}", f"tvl1|{lv}", metric) for lv in LADDER]
        for t, padj in zip(tests, _holm([t["p"] for t in tests])):
            t["p_holm"] = float(padj)
            out.append(t)
    return out


def aggregate(rows, key, metric, fn=np.nanmean):
    groups = {}
    for r in rows:
        groups.setdefault(tuple(r[k] for k in key), []).append(r[metric])
    return {k: float(fn(np.asarray(v, float))) for k, v in groups.items()}


def summary_markdown(rows, rel_rows, machine, tests):
    present = set(r["config"] for r in rows)
    cfgs = [c for c in CONFIGS if c in present] + sorted(present - set(CONFIGS))
    scen = list(dict.fromkeys(r["scenario"] for r in rows))
    n_pairs = len({r["pair_id"] for r in rows})
    L = ["# M02 Hafta 6 – Farnebäck / TV-L1 adil karşılaştırma", ""]
    L += [f"Çift sayısı: {n_pairs} (ayar için kullanılmamış tohumlar), yapılandırma: {len(cfgs)}.",
          "Bilgisayar: " + ", ".join(f"{k}={v}" for k, v in machine.items()), ""]

    def p95(v):
        return float(np.nanpercentile(v, 95))

    L += ["## 1. Genel tablo (tüm çiftler)", "",
          "Büyüme hatası: akışa uydurulan ölçeğin gerçeğe göre hatası. Ort. büyüme hızı hatası: yaprak geneli ortalama",
          "diverjansın hatası (M03'ün raporladığı sayı). Piksel diverjans hatası: nokta nokta diverjans hatası.",
          "Ortalama ve (parantez içinde) ortanca.", "",
          "| Yapılandırma | EPE px (F02 ≤ 1,25) | Büyüme hatası % | Güvenilir noktalarla büyüme hatası % | Ort. büyüme hızı hatası % | Piksel diverjans hatası % | Güvenilir oran | İleri akış süresi ort / p95 sn |",
          "|---|---|---|---|---|---|---|---|"]
    for c in cfgs:
        rs = [r for r in rows if r["config"] == c]
        g = lambda m: np.nanmean([r[m] for r in rs])
        gm = lambda m: f"{np.nanmean([r[m] for r in rs]):.1f} ({np.nanmedian([r[m] for r in rs]):.1f})"
        t = [r["t_flow_s"] for r in rs]
        L.append(f"| {c} | {g('epe'):.3f} | {gm('growth_err_pct')} | {gm('growth_err_rel_pct')} | "
                 f"{gm('mean_div_err_pct')} | {gm('div_err_pct')} | {g('reliable_frac'):.3f} | "
                 f"{np.mean(t):.3f} / {p95(t):.3f} |")

    L += ["", "## 2. Senaryo bazında EPE (px)", "",
          "| Senaryo | " + " | ".join(cfgs) + " |", "|---|" + "---|" * len(cfgs)]
    epe = aggregate(rows, ("scenario", "config"), "epe")
    for s in scen:
        L.append(f"| {s} | " + " | ".join(f"{epe[(s, c)]:.2f}" for c in cfgs) + " |")
    L += ["", "Hedefi (≤ 1,25 px) geçen senaryo sayısı: " + ", ".join(
        f"{c}: {sum(epe[(s, c)] <= 1.25 for s in scen)}/{len(scen)}" for c in cfgs)]

    L += ["", "## 3. Eşleştirilmiş test: TV-L1 − Farnebäck (aynı bileşenlerle)", "",
          "Negatif fark = TV-L1 daha iyi. p: Wilcoxon, Holm düzeltmeli (her ölçüt içinde 4 basamak).", "",
          "| Ölçüt | Basamak | n | Ortalama fark | %95 GA | p (Holm) |", "|---|---|---|---|---|---|"]
    for t in tests:
        L.append(f"| {t['metric']} | {t['a'].split('|')[1]} | {t['n']} | {t['mean_diff']:+.3f} | "
                 f"[{t['ci_lo']:+.3f}, {t['ci_hi']:+.3f}] | {t['p_holm']:.3g} |")

    if rel_rows:
        L += ["", "## 4. Güvenilirlik haritası (\"tam\" yapılandırmalar)", "",
              "AUSE: seyreltme eğrisi ile kehanet eğrisi arası alan (küçük = hatalı noktaları iyi sıralıyor).",
              "Örtüşme yakalama: kapanan yaprak noktalarının güvenilmez bulunma oranı; yanlış alarm: kapanmayan noktaların.", "",
              "| Yöntem | Güven türü | Güvenilir oran | EPE güvenilir / güvenilmez | AUSE (tüm çiftler) | Örtüşme yakalama | Yanlış alarm (örtüşme senaryosu) |",
              "|---|---|---|---|---|---|---|"]
        for m in METHODS:
            for v in REL_VARIANTS:
                rs = [r for r in rel_rows if r["method"] == m and r["variant"] == v]
                if not rs:
                    continue
                g = lambda k, rr=rs: np.nanmean([r.get(k, np.nan) for r in rr])
                ov = [r for r in rs if r["scenario"] == "ortusme"]
                go = lambda k: np.nanmean([r.get(k, np.nan) for r in ov]) if ov else float("nan")
                L.append(f"| {m} | {v} | {g('reliable_frac'):.3f} | {g('epe_reliable'):.3f} / "
                         f"{g('epe_unreliable'):.3f} | {g('ause'):.3f} | {go('occ_recall'):.2f} | "
                         f"{go('false_alarm'):.3f} |")
    return "\n".join(L) + "\n"
