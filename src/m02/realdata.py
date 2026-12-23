"""M02 Hafta 9: Farklı veri setlerinde deneme (gerçek görüntü dizileri).

Sorumlu: Ahmet Eren Aktaş

Rapor 8.1: "farklı veri setlerinde deneme". Gerçek veride her pikselin gerçek kayması bilinmez,
bu yüzden EPE ölçülemez. Bunun yerine, cevap anahtarı gerektirmeyen ya da veri setinin kendi
yaprak etiketlerini (KOMATSUNA'da her kare için elle çizilmiş yaprak maskesi var) kullanan
ölçütler kullanılır:

1. Maske taşıma IoU: kare1 maskesinin her noktası akışla kare2'ye taşınır ve kare2'nin GERÇEK
   maskesiyle örtüşmesi ölçülür. Akış hiç kullanılmasaydı (sıfır akış) örtüşme IoU(m1, m2)
   olurdu; akışın getirdiği iyileşme "akışın doğru yöne doğru kadar gittiğini" gösterir.
   Yeni çıkan yapraklar taşınamayacağı için tam akış bile 1'e ulaşmaz.
2. Görüntü uyum hatası: kare1'in yaprak noktaları ile kare2'de akışın gösterdiği noktaların
   parlaklık farkı (yerel kontrast normalize gri görüntüde). Sıfır akışla karşılaştırılır.
3. Alan büyümesi uyumu: etiketlerden ölçülen alan büyüme hızı ln(A2/A1)/Δt ile
   (a) akışın öngördüğü alan büyümesi (kare1 maskesi akışla taşınınca alanı ne kadar oluyor) ve
   (b) M03'ün raporladığı büyüme hızı (güvenilir noktalardaki diverjansın ortancası)
   karşılaştırılır. (b) yerel genişlemedir; yeni yaprak çıkışını içermez, bu yüzden ikisi tam
   eşit olmak zorunda değildir: ilişki (korelasyon) ve tüm dizi boyunca toplam büyüme bakılır.
4. Güvenilir oran (ileri-geri tutarlılık) ve süre.

M01 yerine veri setinin kendi yaprak etiketleri maske olarak kullanılır; böylece ölçülen fark
yalnızca M02'den (ve M03'ten) gelir.
"""
from __future__ import annotations

import time
from pathlib import Path

import cv2
import numpy as np

from common.contracts import M01Output
from m01.preprocessing import neutralize_background_for_flow
from m01.schema import PlantSequenceLoader
from m02.ablation import ABLATION_CONFIGS, make_engine
from m02.compare import machine_info
from m02.flow import preprocess
from m03.analyzer import KinematicAnalyzer

REAL_CONFIG_NAMES = ("EXP-0", "ABL-1", "ABL-2", "ABL-3", "TAM", "TAM (Farnebäck)")


def m01_from_raw(raw, soil):
    """Veri setinin RawFramePair'inden M01 çıktısı (maske = veri setinin yaprak etiketi)."""
    m1 = (np.asarray(raw.gt_mask_t) > 0).astype(np.uint8)
    m2 = (np.asarray(raw.gt_mask_t1) > 0).astype(np.uint8)
    a = np.asarray(raw.img_t, np.float32) / 255.0          # yükleyici RGB uint8 verir
    b = np.asarray(raw.img_t1, np.float32) / 255.0
    if soil:
        a = neutralize_background_for_flow(a, m1)
        b = neutralize_background_for_flow(b, m2)
    eroded = cv2.erode(m1, np.ones((5, 5), np.uint8))
    dt = float(raw.timestamp_t1_hours - raw.timestamp_t_hours) or 1.0
    return M01Output(raw.dataset_name, raw.plant_id, a, b, m1, m2, eroded, dt)


def _iou(a, b):
    a, b = np.asarray(a, bool), np.asarray(b, bool)
    u = (a | b).sum()
    return float((a & b).sum() / u) if u else np.nan


def splat_mask(mask, flow):
    """Maskenin her noktasını akışla taşır (ileri itme), delikleri 3x3 kapama ile doldurur."""
    ys, xs = np.nonzero(mask)
    h, w = mask.shape
    tx = np.rint(xs + flow[ys, xs, 0]).astype(int)
    ty = np.rint(ys + flow[ys, xs, 1]).astype(int)
    ok = (tx >= 0) & (tx < w) & (ty >= 0) & (ty < h)
    out = np.zeros((h, w), np.uint8)
    out[ty[ok], tx[ok]] = 1
    return cv2.morphologyEx(out, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)).astype(bool)


def photometric_error(img1, img2, flow, region):
    """Kare1 noktası ile kare2'de akışın gösterdiği noktanın normalize gri farkı (ortalama |·|)."""
    to_u8 = lambda im: cv2.cvtColor(np.clip(im * 255, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR)
    g1 = preprocess(to_u8(img1), "norm").astype(np.float32)
    g2 = preprocess(to_u8(img2), "norm").astype(np.float32)
    h, w = region.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    g2w = cv2.remap(g2, xx + flow[..., 0], yy + flow[..., 1], cv2.INTER_LINEAR,
                    borderMode=cv2.BORDER_REPLICATE)
    return float(np.abs(g1 - g2w)[region].mean()), float(np.abs(g1 - g2)[region].mean())


def evaluate_real_pair(cfg, raw, analyzer=None):
    analyzer = analyzer or KinematicAnalyzer()
    m01 = m01_from_raw(raw, cfg["soil"])
    engine = make_engine(cfg)
    t0 = time.perf_counter()
    m02 = engine.compute_flow(m01)
    t = time.perf_counter() - t0
    m03 = analyzer.analyze(m01, m02)
    F = m02.displacement_px
    m1, m2 = m01.mask_t > 0, m01.mask_t1 > 0
    raw01 = m01_from_raw(raw, soil=False)          # görüntü uyumu nötrlenmemiş karelerde ölçülür
    pe_flow, pe_zero = photometric_error(raw01.norm_img_t, raw01.norm_img_t1, F,
                                         m01.eroded_mask_t > 0)
    dt = m01.dt_hours
    a1, a2 = int(m1.sum()), int(m2.sum())
    splat = splat_mask(m1, F)
    a_s = int(splat.sum())
    return dict(
        iou_flow=_iou(splat, m2), iou_zero=_iou(m1, m2),
        photo_err=pe_flow, photo_err_zero=pe_zero,
        g_area=float(np.log(a2 / a1) / dt) if a1 and a2 else np.nan,
        g_flow_area=float(np.log(a_s / a1) / dt) if a1 and a_s else np.nan,
        g_m03=float(m03.mean_growth_rate),
        reliable_ratio=float(m03.reliable_pixel_ratio),
        dt_hours=dt, area1=a1, area2=a2, t_m02_s=t,
    )


def find_plants(data_dir):
    data_dir = Path(data_dir)
    return sorted(p for p in data_dir.iterdir() if (p / "timestamps.csv").exists())


def run_real(plant_dirs, configs=None, dataset="komatsuna", period_hours=4.0, every=1,
             max_pairs=None, threads=1, progress=None):
    """Her bitkinin ardışık kare çiftlerinde (her `every` çiftten biri) tüm satırları koşturur."""
    configs = {k: ABLATION_CONFIGS[k] for k in REAL_CONFIG_NAMES} if configs is None else configs
    analyzer = KinematicAnalyzer()
    old = cv2.getNumThreads()
    cv2.setNumThreads(int(threads))
    rows, skipped = [], []
    try:
        jobs = []
        for pd in plant_dirs:
            loader = PlantSequenceLoader(Path(pd), dataset_name=dataset, expected_period_hours=period_hours)
            for k, raw in enumerate(loader.iter_pairs(step=1)):
                if k % every:
                    continue
                jobs.append(raw)
                if max_pairs and len(jobs) >= max_pairs * len(plant_dirs):
                    break
        warm = True
        for ji, raw in enumerate(jobs):
            pid = f"{raw.plant_id}_{raw.frame_id_t}"
            if raw.gt_mask_t is None or raw.gt_mask_t1 is None or not raw.gt_mask_t.any() \
                    or not raw.gt_mask_t1.any():
                skipped.append(dict(pair_id=pid, reason="etiket (maske) yok veya boş"))
                continue
            if warm:                                   # ısınma: ilk ölçüme nesne kurulumu girmesin
                for cfg in configs.values():
                    evaluate_real_pair(cfg, raw, analyzer)
                warm = False
            for n, cfg in configs.items():
                try:
                    m = evaluate_real_pair(cfg, raw, analyzer)
                except Exception as e:                 # Q02: tek çift tüm deneyi düşürmesin
                    skipped.append(dict(pair_id=pid, config=n, reason=f"{type(e).__name__}: {e}"))
                    continue
                rows.append(dict(dataset=dataset, plant=raw.plant_id, pair_id=pid,
                                 t_hours=raw.timestamp_t_hours, config=n, **m))
            if progress:
                progress(ji + 1, len(jobs))
    finally:
        cv2.setNumThreads(old)
    return rows, skipped, machine_info(threads)


def _corr(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ok = np.isfinite(a) & np.isfinite(b)
    if ok.sum() < 3 or a[ok].std() == 0 or b[ok].std() == 0:
        return np.nan
    return float(np.corrcoef(a[ok], b[ok])[0, 1])


def cumulative_growth(rows, config):
    """Bitki başına tüm dizi boyunca toplam büyüme: Σ g·Δt (log alan oranı biriminde)."""
    out = {}
    for plant in sorted({r["plant"] for r in rows}):
        rs = [r for r in rows if r["plant"] == plant and r["config"] == config]
        out[plant] = dict(
            area=float(np.nansum([r["g_area"] * r["dt_hours"] for r in rs])),
            flow_area=float(np.nansum([r["g_flow_area"] * r["dt_hours"] for r in rs])),
            m03=float(np.nansum([r["g_m03"] * r["dt_hours"] for r in rs])),
            n=len(rs))
    return out


def real_summary_markdown(rows, skipped, machine, configs=REAL_CONFIG_NAMES, title="KOMATSUNA",
                          split=None):
    """split: {bitki: "dev"/"val"/"test"} (veri setinin bölme dosyasından), yalnızca bilgi için."""
    split = split or {}
    present = [c for c in configs if any(r["config"] == c for r in rows)]
    plants = sorted({r["plant"] for r in rows})
    n_pairs = len({r["pair_id"] for r in rows})
    by = {c: [r for r in rows if r["config"] == c] for c in present}
    g = lambda c, k: np.array([r[k] for r in by[c]], float)

    L = [f"# M02 – Gerçek veride deneme: {title}", "",
         f"Bitki: {len(plants)} ({', '.join(plants)}), kare çifti: {n_pairs}. Maske: veri setinin kendi yaprak "
         "etiketi (M01 yerine), böylece fark yalnızca M02/M03'ten gelir. Ayarların hiçbiri bu veride yapılmadı.",
         "Bilgisayar: " + ", ".join(f"{k}={v}" for k, v in machine.items()), ""]
    if not rows:
        return "\n".join(L + ["Hiç çift işlenemedi."]) + "\n"
    r0 = by[present[0]]
    iou0 = float(np.nanmean([r["iou_zero"] for r in r0]))
    pe0 = float(np.nanmean([r["photo_err_zero"] for r in r0]))
    L += ["## 1. Akış kalitesi (gerçek cevap gerektirmeyen ölçütler)", "",
          f"Sıfır akış (hiç hareket yok varsayımı): maske IoU {iou0:.3f}, görüntü uyum hatası {pe0:.1f}.", "",
          "| Satır | Maske taşıma IoU (ort.) | IoU kazancı (sıfır akışa göre) | Maske IoU'su düşen çift | "
          "Görüntü uyum hatası | Güvenilir oran | Süre ort / p95 sn |",
          "|---|---|---|---|---|---|---|"]
    for c in present:
        iou, z = g(c, "iou_flow"), g(c, "iou_zero")
        t = g(c, "t_m02_s")
        rel = f"{np.nanmean(g(c, 'reliable_ratio')):.2f}" if ABLATION_CONFIGS[c]["fb"] else "—"
        L.append(f"| {c} | {np.nanmean(iou):.3f} | {np.nanmean(iou - z):+.3f} | "
                 f"{int(np.sum(iou < z))}/{len(iou)} | {np.nanmean(g(c, 'photo_err')):.1f} | "
                 f"{rel} | {t.mean():.2f} / {np.percentile(t, 95):.2f} |")

    L += ["", "## 2. Büyüme: etiketlerden ölçülen alan büyümesi ile karşılaştırma", "",
          "Alan büyümesi ln(A2/A1)/Δt etiketlerden. 'Akış öngörüsü' = kare1 maskesi akışla taşınınca alanı: ln(A_taşınan/A1)/Δt.",
          "'M03' = güvenilir noktalardaki diverjansın ortancası (yerel genişleme; yeni yaprak çıkışını içermez).",
          "r: çiftler üzerinden Pearson korelasyonu. Toplam: tüm dizi boyunca Σ g·Δt (bitkiler ortalaması).", "",
          "| Satır | r (akış öngörüsü, alan) | r (M03, alan) | Toplam alan büyümesi | Toplam: akış öngörüsü | Toplam: M03 |",
          "|---|---|---|---|---|---|"]
    for c in present:
        cg = cumulative_growth(rows, c)
        mean = lambda k: np.mean([v[k] for v in cg.values()])
        L.append(f"| {c} | {_corr(g(c, 'g_flow_area'), g(c, 'g_area')):.2f} | "
                 f"{_corr(g(c, 'g_m03'), g(c, 'g_area')):.2f} | {mean('area'):.2f} | "
                 f"{mean('flow_area'):.2f} | {mean('m03'):.2f} |")

    L += ["", "## 3. Bitki bazında (TAM)", "",
          "| Bitki | Bölme | Çift | Maske IoU sıfır → TAM | Toplam alan büyümesi | Toplam akış öngörüsü | Toplam M03 |",
          "|---|---|---|---|---|---|---|"]
    if "TAM" in by:
        cg = cumulative_growth(rows, "TAM")
        for p in plants:
            rs = [r for r in by["TAM"] if r["plant"] == p]
            L.append(f"| {p} | {split.get(p, '—')} | {len(rs)} | {np.nanmean([r['iou_zero'] for r in rs]):.3f} → "
                     f"{np.nanmean([r['iou_flow'] for r in rs]):.3f} | {cg[p]['area']:.2f} | "
                     f"{cg[p]['flow_area']:.2f} | {cg[p]['m03']:.2f} |")

    L += ["", "## 4. Başarısız / atlanan çiftler (gizlenmeden)", ""]
    if "TAM" in by:
        worse = [r for r in by["TAM"] if r["iou_flow"] < r["iou_zero"]]
        L.append(f"TAM'da maske taşıma IoU'su sıfır akıştan KÖTÜ olan çift: {len(worse)}/{len(by['TAM'])}.")
        for r in sorted(worse, key=lambda r: r["iou_flow"] - r["iou_zero"])[:10]:
            L.append(f"- {r['pair_id']}: IoU {r['iou_zero']:.3f} → {r['iou_flow']:.3f}, "
                     f"alan {r['area1']} → {r['area2']} px")
    if skipped:
        L.append(f"Atlanan: {len(skipped)} (çift/satır).")
        for s in skipped[:10]:
            L.append(f"- {s['pair_id']} {s.get('config', '')}: {s['reason']}")
    return "\n".join(L) + "\n"
