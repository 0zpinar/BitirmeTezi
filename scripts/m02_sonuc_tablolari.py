"""M02 sonuç tabloları — tüm deneyler tek komutla (rapor 8.2, 8–9. hafta kilometre taşı:
"Sonuçlar ... tek komutla tekrar üretilebiliyor mu?").

Sorumlu: Ahmet Eren Aktaş

Kullanım:
  python scripts/m02_sonuc_tablolari.py              # eksik deneyleri koşturur, var olanları yeniden kullanır
  python scripts/m02_sonuc_tablolari.py --yeniden    # tüm deneyleri baştan koşturur
  python scripts/m02_sonuc_tablolari.py --hizli      # her deneyin hızlı sürümü (deneme amaçlı)

Toplanan deneyler (her biri kendi betiğiyle de tek başına çalışır):
  1. Hafta 6  yöntem karşılaştırması ve güvenilirlik  scripts/m02_compare_methods.py -> outputs/m02/karsilastirma
  2. Hafta 8  bileşen deneyi (Tablo 6.2)              scripts/m02_bilesen_deneyi.py -> outputs/m02/bilesen_deneyi
  3. Hafta 9  gerçek veride deneme (KOMATSUNA)        scripts/m02_gercek_veri.py    -> outputs/m02/gercek_veri/komatsuna
Çıktı: outputs/m02/sonuc_tablolari/M02_Sonuc_Tablolari.md (+ ozet.csv)
Gerçek veri yoksa 3. deney atlanır ve bu açıkça yazılır.
"""
import argparse
import csv
import datetime as _dt
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
OUT_M02 = PROJECT_ROOT / "outputs" / "m02"

EXPERIMENTS = [
    dict(key="karsilastirma", title="Hafta 6 – Yöntem karşılaştırması ve güvenilirlik haritası",
         script="m02_compare_methods.py", out=OUT_M02 / "karsilastirma", quick=["--quick", "--n-plants", "2"]),
    dict(key="bilesen", title="Hafta 8 – Bileşen deneyi (Tablo 6.2)",
         script="m02_bilesen_deneyi.py", out=OUT_M02 / "bilesen_deneyi", quick=["--quick"]),
    dict(key="gercek", title="Hafta 9 – Gerçek veride deneme (KOMATSUNA)",
         script="m02_gercek_veri.py", out=OUT_M02 / "gercek_veri" / "komatsuna",
         quick=["--every", "6"], needs=PROJECT_ROOT / "data" / "processed" / "komatsuna"),
]


def read_csv(path):
    if not Path(path).exists():
        return []
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def fnum(rows, key):
    v = []
    for r in rows:
        try:
            v.append(float(r[key]))
        except (KeyError, TypeError, ValueError):
            pass
    return np.array(v, float)


def git_commit():
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=PROJECT_ROOT,
                              capture_output=True, text=True, timeout=10).stdout.strip() or "?"
    except Exception:
        return "?"


def run_experiment(exp, quick, out):
    cmd = [sys.executable, str(PROJECT_ROOT / "scripts" / exp["script"]), "--out", str(out)]
    if quick:
        cmd += exp["quick"]
    print(f"\n=== {exp['title']} ===\n" + " ".join(cmd), flush=True)
    return subprocess.run(cmd, cwd=PROJECT_ROOT).returncode


def headline(exps_out):
    """Rapor hedeflerine göre tek tabloluk özet (F02, F03, Q01 ve gerçek veri)."""
    rows = []
    comp = read_csv(exps_out["karsilastirma"] / "per_pair.csv")
    for cfg, name in (("tvl1|tam", "TV-L1 tam"), ("farneback|tam", "Farnebäck tam")):
        rs = [r for r in comp if r.get("config") == cfg]
        if rs:
            t = fnum(rs, "t_flow_s")
            rows.append(dict(kaynak="Hafta 6 karşılaştırma", satir=name,
                             olcut="EPE px (F02 ≤ 1,25)", deger=f"{np.nanmean(fnum(rs, 'epe')):.3f}"))
            rows.append(dict(kaynak="Hafta 6 karşılaştırma", satir=name,
                             olcut="İleri akış süresi p95 sn (Q01 ≤ 2)", deger=f"{np.percentile(t, 95):.2f}"))
    abl = read_csv(exps_out["bilesen"] / "per_pair.csv")
    for cfg in ("EXP-0", "ABL-3", "TAM"):
        rs = [r for r in abl if r.get("config") == cfg]
        if rs:
            g = fnum(rs, "growth_abs_err_pct")
            rows.append(dict(kaynak="Hafta 8 bileşen deneyi", satir=cfg, olcut="Büyüme hızı hatası % ort. / ortanca (F03 ≤ 5)",
                             deger=f"{np.nanmean(g):.1f} / {np.nanmedian(g):.1f}"))
            rows.append(dict(kaynak="Hafta 8 bileşen deneyi", satir=cfg, olcut="F03'ü geçen çift",
                             deger=f"{int(np.sum(g <= 5))}/{len(g)}"))
            rows.append(dict(kaynak="Hafta 8 bileşen deneyi", satir=cfg, olcut="M02 süresi p95 sn (Q01 ≤ 2)",
                             deger=f"{np.percentile(fnum(rs, 't_m02_s'), 95):.2f}"))
    real = read_csv(exps_out["gercek"] / "per_pair.csv")
    for cfg in ("EXP-0", "TAM"):
        rs = [r for r in real if r.get("config") == cfg]
        if rs:
            iou, z = fnum(rs, "iou_flow"), fnum(rs, "iou_zero")
            rows.append(dict(kaynak="Hafta 9 KOMATSUNA", satir=cfg, olcut="Maske taşıma IoU (sıfır akış → akış)",
                             deger=f"{np.nanmean(z):.3f} → {np.nanmean(iou):.3f}"))
            rows.append(dict(kaynak="Hafta 9 KOMATSUNA", satir=cfg, olcut="M02 süresi p95 sn (Q01 ≤ 2)",
                             deger=f"{np.percentile(fnum(rs, 't_m02_s'), 95):.2f}"))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--yeniden", action="store_true", help="var olan sonuçları kullanmadan hepsini koştur")
    ap.add_argument("--hizli", action="store_true", help="her deneyin hızlı sürümü")
    ap.add_argument("--atla", nargs="*", default=[], choices=[e["key"] for e in EXPERIMENTS],
                    help="koşturulmayacak deneyler (var olan sonucu kullanılır)")
    ap.add_argument("--out", default=str(OUT_M02 / "sonuc_tablolari"))
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    status, exps_out = {}, {}
    for exp in EXPERIMENTS:
        eo = exp["out"] if not args.hizli else exp["out"].parent / (exp["out"].name + "_hizli")
        exps_out[exp["key"]] = eo
        have = (eo / "summary.md").exists()
        if exp.get("needs") and not Path(exp["needs"]).exists() and not have:
            status[exp["key"]] = f"ATLANDI: veri yok ({Path(exp['needs']).relative_to(PROJECT_ROOT)})"
            continue
        if exp["key"] in args.atla or (have and not args.yeniden):
            status[exp["key"]] = "var olan sonuç kullanıldı" if have else "ATLANDI (istek üzerine)"
            continue
        rc = run_experiment(exp, args.hizli, eo)
        status[exp["key"]] = "koşturuldu" if rc == 0 else f"HATA (çıkış kodu {rc})"

    summary_rows = headline(exps_out)
    with open(out / "ozet.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["kaynak", "satir", "olcut", "deger"])
        w.writeheader()
        w.writerows(summary_rows)

    L = ["# M02 Sonuç Tabloları (Ahmet Eren Aktaş)", "",
         f"Üretildi: {_dt.datetime.now().strftime('%Y-%m-%d %H:%M')}, git commit {git_commit()}, "
         f"komut: `python scripts/m02_sonuc_tablolari.py{' --hizli' if args.hizli else ''}`.", "",
         "| Deney | Durum | Çıktı klasörü |", "|---|---|---|"]
    for exp in EXPERIMENTS:
        L.append(f"| {exp['title']} | {status[exp['key']]} | `{exps_out[exp['key']].relative_to(PROJECT_ROOT)}` |")
    L += ["", "## Özet (rapor hedeflerine göre)", "", "| Kaynak | Satır | Ölçüt | Değer |", "|---|---|---|---|"]
    L += [f"| {r['kaynak']} | {r['satir']} | {r['olcut']} | {r['deger']} |" for r in summary_rows]
    for exp in EXPERIMENTS:
        sm = exps_out[exp["key"]] / "summary.md"
        L += ["", "---", "", f"# {exp['title']}", ""]
        if sm.exists():
            body = sm.read_text(encoding="utf-8").split("\n", 1)[-1]   # kendi başlığını at
            L.append(body.replace("\n## ", "\n### "))
            mj = exps_out[exp["key"]] / "machine.json"
            if mj.exists():
                L.append(f"\n_Bilgisayar: {json.loads(mj.read_text(encoding='utf-8'))}_")
        else:
            L.append(f"Sonuç yok: {status[exp['key']]}.")
    (out / "M02_Sonuc_Tablolari.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[:12 + len(summary_rows) + 6]))
    print(f"\nYazıldı: {out / 'M02_Sonuc_Tablolari.md'}")
    return 0 if all(not s.startswith("HATA") for s in status.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
