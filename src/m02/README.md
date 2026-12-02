# M02 – Hareket Ölçümü (Optik Akış)

Sorumlu: **Ahmet Eren Aktaş**

| Dosya | Hafta | Ne yapar |
|---|---|---|
| `synth.py` | 1 | Yaprağı bilinen oranda (%2/%5/%10) büyüterek kare çifti üretir; gerçek akışı (u,v) ve gerçek diverjansı kaydeder. Düzgün / bölgesel büyüme, dönme, kamera titremesi, ışık, gürültü. |
| `procedural.py` | 1 | Gerçek veri gelene kadar Arabidopsis benzeri yapay rozet görüntüsü. |
| `flow.py` | 2 | `compute_flow(kare1, kare2, "farneback" \| "tvl1")` ve ileri-geri güvenilirlik haritası. |
| `metrics.py` | 2 | EPE (F02), kenar / iç bölge EPE (R01 göstergesi), kaba ölçek teşhisi. |

## Komutlar
```powershell
.\.venv\Scripts\python.exe scripts/m02_generate_dataset.py            # 500 çift -> data/synthetic_benchmark/m02/
.\.venv\Scripts\python.exe scripts/m02_run_experiment.py --split test  # -> outputs/m02/summary.md
.\.venv\Scripts\pytest.exe tests/test_m02_synth.py tests/test_m02_flow.py
```

Gerçek yaprak görüntüleri için: klasöre `<ad>_rgb.png` + `<ad>_mask.png` koyup
`m02_generate_dataset.py --source <klasör>` verin.

## Sonuçlar (test kümesi, 100 çift, yapay veri)
| Yöntem | EPE (F02 ≤ 1,25 px) | Süre p95 (Q01 ≤ 2 sn) |
|---|---|---|
| Farnebäck | 0,47 px | 0,04 sn |
| TV-L1 | 0,69 px | 1,78 sn |
