"""M02 (Hafta 2): Farnebäck ve TV-L1'i yapay test verisinde aynı koşullarda karşılaştırır.

Sorumlu: Ahmet Eren Aktaş

Kullanım:
  python scripts/m02_generate_dataset.py
  python scripts/m02_run_experiment.py --split test
Çıktılar (outputs/ .gitignore'da): outputs/m02/per_pair.csv, summary.md, examples.png
"""
import argparse
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from m01.schema import safe_imwrite  # noqa: E402
from m02.flow import forward_backward_reliability, timed_flow  # noqa: E402
from m02.metrics import epe_map, eval_mask, evaluate  # noqa: E402
from m02.synth import load_pair  # noqa: E402


def flow_to_color(flow, max_mag=None):
    mag, ang = cv2.cartToPolar(flow[..., 0], flow[..., 1])
    max_mag = max_mag or (np.percentile(mag, 99) + 1e-6)
    hsv = np.zeros((*flow.shape[:2], 3), np.uint8)
    hsv[..., 0] = (ang * 90 / np.pi).astype(np.uint8)
    hsv[..., 1] = 255
    hsv[..., 2] = np.clip(mag / max_mag * 255, 0, 255).astype(np.uint8)
    return cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)


def heat(e, vmax=3.0):
    return cv2.applyColorMap(np.clip(e / vmax * 255, 0, 255).astype(np.uint8), cv2.COLORMAP_INFERNO)


def label(img, text):
    img = img.copy()
    cv2.putText(img, text, (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.putText(img, text, (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 1, cv2.LINE_AA)
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(PROJECT_ROOT / "data" / "synthetic_benchmark" / "m02"))
    ap.add_argument("--split", default="test")
    ap.add_argument("--methods", default="farneback,tvl1")
    ap.add_argument("--out", default=str(PROJECT_ROOT / "outputs" / "m02"))
    args = ap.parse_args()

    data, out = Path(args.data), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    if not (data / "index.csv").exists():
        import subprocess

        print(f"[BİLGİ] {data / 'index.csv'} bulunamadı; örnek yapay veri kümesi üretiliyor...")
        subprocess.run(
            [
                sys.executable,
                str(PROJECT_ROOT / "scripts" / "m02_generate_dataset.py"),
                "--out",
                str(data),
                "--n-plants",
                "10",
                "--pairs-per-plant",
                "4",
            ],
            check=True,
        )
    idx = pd.read_csv(data / "index.csv")
    idx = idx[idx.split == args.split]
    methods = args.methods.split(",")
    rows, examples = [], []

    for i, r in enumerate(idx.itertuples()):
        pair = load_pair(data / r.file)
        for m in methods:
            flow, t = timed_flow(pair.frame1, pair.frame2, m)
            _, rel, _ = forward_backward_reliability(pair.frame1, pair.frame2, m)
            ev = evaluate(flow, pair, reliable=rel)
            rows.append({"file": r.file, "method": m, "scale": r.scale, "mode": r.mode,
                         "shake": bool(r.shake_x or r.shake_y), "time_s": t, **ev})
            if i < 2:
                examples.append((r.file, m, pair, flow))
        print(f"\r{i + 1}/{len(idx)}", end="", flush=True)
    print()

    df = pd.DataFrame(rows)
    df.to_csv(out / "per_pair.csv", index=False)

    agg = dict(epe=("epe", "mean"), epe_border=("epe_border", "mean"),
               epe_interior=("epe_interior", "mean"), growth_err_pct=("growth_err_pct", "mean"),
               reliable_frac=("reliable_frac", "mean"), epe_reliable=("epe_reliable", "mean"),
               time_mean=("time_s", "mean"), time_p95=("time_s", lambda x: np.percentile(x, 95)),
               n=("epe", "size"))
    by_m = df.groupby("method").agg(**agg)
    by_ms = df.groupby(["method", "scale"]).agg(**agg)
    by_shake = df.groupby(["method", "shake"]).agg(epe=("epe", "mean"), n=("epe", "size"))

    target = 1.25
    with open(out / "summary.md", "w", encoding="utf-8") as f:
        f.write(f"# M02 yapay büyüme deneyi — küme: {args.split}, {len(idx)} çift\n\n")
        f.write("## Yönteme göre\n\n" + by_m.round(3).to_markdown() + "\n\n")
        for m in methods:
            ok = by_m.loc[m, "epe"] <= target
            f.write(f"- **{m}**: ortalama EPE {by_m.loc[m, 'epe']:.3f} px → F02 hedefi (≤ {target}) "
                    f"{'SAĞLANDI' if ok else 'SAĞLANMADI'}; p95 süre {by_m.loc[m, 'time_p95']:.2f} sn "
                    f"(Q01 ≤ 2 sn {'OK' if by_m.loc[m, 'time_p95'] <= 2 else 'AŞILDI'})\n")
        f.write("\n## Yöntem × büyüme oranı\n\n" + by_ms.round(3).to_markdown() + "\n\n")
        f.write("## Kamera titremesi etkisi\n\n" + by_shake.round(3).to_markdown() + "\n\n")
        f.write("Not: growth_err_pct, akışa tek ölçek uydurularak bulunan hızlı bir teşhistir; "
                "asıl büyüme hızı (diverjans) hesabı M03'tedir.\n")

    # örnek görseller
    tiles = []
    for fn, m, pair, flow in examples:
        em = eval_mask(pair.mask1)
        e = epe_map(flow, pair.flow_gt)
        e[~em] = 0
        mm = np.abs(pair.flow_gt).max() + 1e-6
        tiles.append(np.hstack([
            label(pair.frame1, f"{fn[:-4]} kare1"), label(pair.frame2, "kare2"),
            label(flow_to_color(pair.flow_gt, mm), "gercek akis"),
            label(flow_to_color(flow, mm), f"{m}"),
            label(heat(e), f"EPE {e[em].mean():.2f}px")]))
    if tiles:
        safe_imwrite(out / "examples.png", np.vstack(tiles))
    print((out / "summary.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
