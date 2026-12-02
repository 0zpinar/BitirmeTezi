"""M03 ilk gerçek veri denemesi: KOMATSUNA bitkisinin büyüme hızı grafiği.

Ne yapar?
    1. Bir KOMATSUNA bitkisinin 4 saatte bir çekilmiş fotoğraflarını sırayla okur.
    2. Her ardışık kare çiftini M01 (Ahmed Taha) ile hazırlar: hizalama, yaprak maskesi, ışık dengeleme.
    3. Okları geçici olarak Farnebäck ile bulur (M02 hazır olunca onun çıktısı kullanılacak).
    4. M03 ile büyüme hızını iki yoldan hesaplar:
         - içeriden: güvenilir piksellerdeki diverjansın ortancası (KinematicAnalyzer)
         - sınırdan: Green teoremi ile yaprak kenarından dışarı çıkan akış / alan
    5. Bağımsız bir referansla karşılaştırır: elle çizilmiş yaprak maskelerinin alanındaki
       göreli artış [(A_t+1 - A_t) / A_t / dt]. Bu, raporda "Referans (en basit) yöntem".
    6. Günlük ortalamaları tabloya basar; CSV ve grafiği outputs/ klasörüne kaydeder.

Çalıştırma:
    .\\.venv\\Scripts\\python.exe scripts\\m03_komatsuna_buyume.py
    .\\.venv\\Scripts\\python.exe scripts\\m03_komatsuna_buyume.py --plant komatsuna_p03
Rapor karşılığı: Bölüm 8.2 Hafta 3-4 "KOMATSUNA büyüme grafiği", F03, Bölüm 2.2 (farklı veri setinde deneme)
Sorumlu: Sinan Kabak
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
import sys

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from common.contracts import M02Output  # noqa: E402
from common.errors import PlantKinematicsError  # noqa: E402
from m01.preprocessing import M01Preprocessor  # noqa: E402
from m01.schema import PlantSequenceLoader  # noqa: E402
from m03.analyzer import KinematicAnalyzer  # noqa: E402
from m03.kinematics import green_check  # noqa: E402


def gri(img01: np.ndarray) -> np.ndarray:
    """M01'in [0, 1] aralığındaki görüntüsünü Farnebäck için 8-bit griye çevirir."""
    img8 = (np.clip(img01, 0.0, 1.0) * 255).astype(np.uint8)
    return img8 if img8.ndim == 2 else cv2.cvtColor(img8, cv2.COLOR_RGB2GRAY)


def farneback_m02(m01_out, plant_id: str) -> M02Output:
    """GEÇİCİ M02: Farnebäck ile ok haritası. Güven haritası şimdilik her yerde 1."""
    flow = cv2.calcOpticalFlowFarneback(gri(m01_out.norm_img_t), gri(m01_out.norm_img_t1), None,
                                        0.5, 3, 15, 5, 5, 1.2, cv2.OPTFLOW_FARNEBACK_GAUSSIAN)
    h, w = flow.shape[:2]
    return M02Output(
        plant_id=plant_id,
        displacement_px=flow,
        velocity_field=np.dstack([flow, np.zeros((h, w), np.float32)]) / m01_out.dt_hours,
        confidence_map=np.ones((h, w), np.float32),
        dt_hours=m01_out.dt_hours,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="KOMATSUNA büyüme hızı grafiği (M03)")
    parser.add_argument("--plant", default="komatsuna_p01", help="Bitki klasörü adı (komatsuna_p01 ... p05)")
    parser.add_argument("--data-dir", type=Path, default=PROJECT_ROOT / "data" / "processed" / "komatsuna")
    parser.add_argument("--sigma", type=float, default=2.0, help="Türevden önce yumuşatma (önerilen 2-4)")
    args = parser.parse_args()

    loader = PlantSequenceLoader(args.data_dir / args.plant, dataset_name="komatsuna", expected_period_hours=4.0)
    m01 = M01Preprocessor()
    m03 = KinematicAnalyzer(sigma=args.sigma)

    satirlar = []
    atlanan = 0
    for pair in loader.iter_pairs():
        try:
            m01_out = m01.process(pair)
        except PlantKinematicsError as hata:          # ör. bitki çok küçük, karanlık kare
            atlanan += 1
            print(f"  atlandı ({pair.timestamp_t_hours:5.0f}. saat): {hata.message}")
            continue
        m02_out = farneback_m02(m01_out, pair.plant_id)
        m03_out = m03.analyze(m01_out, m02_out)
        green = green_check(m02_out.displacement_px, m01_out.mask_t, m01_out.dt_hours, args.sigma)

        alan_t = int((pair.gt_mask_t > 0).sum())       # elle çizilmiş maskeden yaprak alanı (piksel)
        alan_t1 = int((pair.gt_mask_t1 > 0).sum())
        satirlar.append({
            "saat": pair.timestamp_t_hours,
            "alan_px": alan_t,
            "icten_yuzde_saat": 100 * m03_out.mean_growth_rate,
            "sinirdan_yuzde_saat": 100 * green["buyume_hizi_sinirdan"],
            "maske_alani_yuzde_saat": 100 * (alan_t1 - alan_t) / max(alan_t, 1) / m01_out.dt_hours,
            "guvenilir_oran": m03_out.reliable_pixel_ratio,
            "green_uyum": green["uyum"],
        })

    if not satirlar:
        print("Hiç geçerli kare çifti yok.")
        return

    # Günlük ortalamalar (4 saatte bir ölçüm -> günde 6 ölçüm; tek tek ölçümler gürültülü)
    print(f"\n{args.plant}: {len(satirlar)} kare çifti işlendi, {atlanan} çift atlandı. Değerler: % / saat\n")
    print(f"{'gün':>3} | {'içeriden (M03)':>14} | {'sınırdan (Green)':>16} | {'maske alanı (referans)':>22}")
    print("-" * 66)
    gunler = sorted({int(s["saat"] // 24) for s in satirlar})
    gunluk = []
    for gun in gunler:
        s = [r for r in satirlar if int(r["saat"] // 24) == gun]
        ort = {k: float(np.mean([r[k] for r in s])) for k in ("icten_yuzde_saat", "sinirdan_yuzde_saat", "maske_alani_yuzde_saat")}
        gunluk.append((gun, ort))
        print(f"{gun:>3} | {ort['icten_yuzde_saat']:>14.2f} | {ort['sinirdan_yuzde_saat']:>16.2f} | {ort['maske_alani_yuzde_saat']:>22.2f}")

    ref = np.array([r["maske_alani_yuzde_saat"] for r in satirlar])
    for ad, anahtar in (("içeriden", "icten_yuzde_saat"), ("sınırdan", "sinirdan_yuzde_saat")):
        deger = np.array([r[anahtar] for r in satirlar])
        print(f"\n{ad:>9}: ortalama {deger.mean():.2f} %/saat | referans {ref.mean():.2f} %/saat "
              f"| referansla korelasyon {np.corrcoef(deger, ref)[0, 1]:.2f}")
    print(f"Green uyumu (en düşük): {min(r['green_uyum'] for r in satirlar):.3f}")

    cikti_dir = PROJECT_ROOT / "outputs"
    cikti_dir.mkdir(parents=True, exist_ok=True)
    csv_yolu = cikti_dir / f"m03_{args.plant}_buyume.csv"
    with csv_yolu.open("w", newline="", encoding="utf-8") as f:
        yazici = csv.DictWriter(f, fieldnames=list(satirlar[0].keys()))
        yazici.writeheader()
        yazici.writerows(satirlar)
    print(f"\nCSV kaydedildi: {csv_yolu}")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("Grafik için matplotlib gerekli: .\\.venv\\Scripts\\pip.exe install matplotlib")
        return

    saat_gun = np.array([r["saat"] for r in satirlar]) / 24
    fig, (ust, alt) = plt.subplots(2, 1, figsize=(9, 7), sharex=True)
    ust.plot(saat_gun, [r["alan_px"] for r in satirlar], color="#2e7d32", marker="o", ms=3)
    ust.set_ylabel("Yaprak alanı (piksel)")
    ust.set_title(f"{args.plant}: bitki büyüdükçe yaprak alanı artıyor")
    ust.grid(alpha=0.3)

    gx = [g + 0.5 for g, _ in gunluk]
    alt.plot(gx, [o["maske_alani_yuzde_saat"] for _, o in gunluk], color="#9e9e9e", lw=3, marker="s", label="Referans: maske alanındaki artış")
    alt.plot(gx, [o["icten_yuzde_saat"] for _, o in gunluk], color="#1565c0", marker="o", label="M03 içeriden (diverjans ortancası)")
    alt.plot(gx, [o["sinirdan_yuzde_saat"] for _, o in gunluk], color="#e65100", marker="^", label="M03 sınırdan (Green teoremi)")
    alt.axhline(0, color="black", lw=0.8)
    alt.set_xlabel("Gün")
    alt.set_ylabel("Büyüme hızı (% / saat, günlük ortalama)")
    alt.legend(loc="upper left", fontsize=9)
    alt.grid(alpha=0.3)
    fig.tight_layout()
    png_yolu = cikti_dir / f"m03_{args.plant}_buyume.png"
    fig.savefig(png_yolu, dpi=120)
    print(f"Grafik kaydedildi: {png_yolu}")


if __name__ == "__main__":
    main()