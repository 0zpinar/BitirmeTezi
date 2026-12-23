# M02 – Hareket Ölçümü (Optik Akış)

Sorumlu: **Ahmet Eren Aktaş**

| Dosya | Hafta | Ne yapar |
|---|---|---|
| `synth.py` | 1 | Yaprağı bilinen oranda (%2/%5/%10) büyüterek kare çifti üretir; gerçek akışı (u,v) ve gerçek diverjansı kaydeder. Düzgün / bölgesel büyüme, dönme, kamera titremesi, ışık, gürültü. |
| `procedural.py` | 1 | Gerçek veri gelene kadar Arabidopsis benzeri yapay rozet görüntüsü. |
| `flow.py` | 2 | `compute_flow(kare1, kare2, "farneback" \| "tvl1")` ve ileri-geri güvenilirlik haritası. |
| `metrics.py` | 2 | EPE (F02), kenar / iç bölge EPE (R01 göstergesi), kaba ölçek teşhisi. |
| `flow.py` (ek) | 3 | Yerel kontrast normalizasyonu (`prep="norm"`), parlama giderme (Tip-4), kaba-ince hesap: maskelerden afin hizalama + artık akış (`compute_flow_prealigned`, Tip-3). |
| `scenarios.py` | 3 | 8 zor senaryo: temel, düz yaprak, büyük hareket, ışık, gölge, bulanıklık, parlama, gürültü. |
| `engines.py` | 3 | Ekip arayüzü: `FarnebackEngine`, `TVL1Engine` (`OpticalFlowEngineBase`, M01Output → M02Output). |
| `flow.py` (ek) | 5 | `measure_motion` (tek giriş noktası), `select_frame_step` (ADR-02: hareket 1–4 px), ileri-geri kontrol tek fonksiyonda (`fb_consistency`; `engines.py` de bunu kullanır). |
| `flow.py` (ek) | 6 | Güvenilirlik haritası `reliability_map`: ikili / sürekli (0–1) güven, hareket sınırı testi (`motion_boundary`). Motorlarda `confidence_mode="soft"`, `boundary_check=True` seçenekleri. |
| `scenarios.py` (ek) | 6 | `make_overlap_pair`: Tip-1 yaprak örtüşmesi; kapanan noktalar biliniyor. |
| `metrics.py` (ek) | 6 | Diverjans hatası (M03 formülü), seyreltme eğrisi / AUSE, örtüşme yakalama ve yanlış alarm oranı. |
| `flow.py` (ek) | 7 | Kaba-ince akışta toprak takası `bg_swap` (ışığı uydurulmuş kare1 toprağı): yaprak kenarında eksik ölçülen büyümeyi azaltır. `RECOMMENDED` ve `measure_motion` kullanıyor; motorlarda `TVL1Engine(bg_swap=True)` seçeneği. |
| `ablation.py` | 8 | Bileşen deneyi (rapor Tablo 6.2: EXP-0, ABL-1..3 + tam sistemden tek bileşen çıkarma), M01 → M02 → M03 zinciriyle; yapay kuraklık serisinde alarm. |
| `engines.py` (ek) | 10 | Girdi denetimi: boyut farkı ve NaN için kodlu hata; siyah / düz karede güven 0 (M03 düşük güven uyarısı verir). |
| `realdata.py` | 9 | Gerçek veride deneme (KOMATSUNA): maske taşıma IoU, görüntü uyumu, alan büyümesi uyumu, süre. |
| `compare.py` | 6 | Adil karşılaştırma: aynı veri (ayarda kullanılmamış tohumlar), aynı bilgisayar ve iş parçacığı, ısınma, karışık sıra, her bileşen iki yönteme de; eşleştirilmiş Wilcoxon + bootstrap. |

## Komutlar
```powershell
.\.venv\Scripts\python.exe scripts/m02_generate_dataset.py            # 500 çift -> data/synthetic_benchmark/m02/
.\.venv\Scripts\python.exe scripts/m02_run_experiment.py --split test  # -> outputs/m02/summary.md
.\.venv\Scripts\python.exe scripts/m02_run_scenarios.py --n-plants 5 # -> outputs/m02/scenarios.md
.\.venv\Scripts\python.exe scripts/m02_compare_methods.py         # Hafta 6 -> outputs/m02/karsilastirma/summary.md (~15-20 dk)
.\.venv\Scripts\pytest.exe tests/test_m02_synth.py tests/test_m02_flow.py tests/test_m02_week3.py tests/test_m02_week5.py tests/test_m02_week6.py tests/test_m02_week7.py tests/test_m02_week8.py tests/test_m02_week9.py tests/test_m02_week10.py
```

Deney betikleri tablo için ek olarak `pandas` ve `tabulate` ister
(`.\.venv\Scripts\pip.exe install pandas tabulate`). Testler bunlara ihtiyaç duymaz.

M01 → M02 hattında kullanım:
```python
from m02 import TVL1Engine            # veya FarnebackEngine
m02_out = TVL1Engine().compute_flow(m01_out)   # M02Output: displacement_px, velocity_field, confidence_map
```

Ekip sözleşmesi olmadan doğrudan numpy ile:
```python
from m02.flow import measure_motion, RECOMMENDED
out = measure_motion(kare1, kare2, maske1, maske2, **RECOMMENDED)
out["flow"], out["reliable"], out["reliable_frac"], out["low_confidence"]
```

Gerçek yaprak görüntüleri için: klasöre `<ad>_rgb.png` + `<ad>_mask.png` koyup
`m02_generate_dataset.py --source <klasör>` verin.

## Sonuçlar (test kümesi, 100 çift, yapay veri)
| Yöntem | EPE (F02 ≤ 1,25 px) | Süre p95 (Q01 ≤ 2 sn) |
|---|---|---|
| Farnebäck | 0,47 px | 0,04 sn |
| TV-L1 | 0,69 px | 1,78 sn |

## Hafta 3: zor senaryo deneyi (5 doğrulama bitkisi / senaryo, EPE px, hedef ≤ 1,25)
| Senaryo | Farnebäck | TV-L1 | Önerilen (TV-L1 + norm + parlama + kaba hizalama) |
|---|---|---|---|
| temel | 0,31 | 0,21 | 0,17 |
| düz yaprak (R01) | 0,96 | 0,71 | 0,41 |
| büyük hareket (Tip-3) | 2,28 | 3,69 | 0,27 |
| ışık değişimi | 0,41 | 8,68 | 0,16 |
| gölge | 0,38 | 4,13 | 0,31 |
| bulanıklık | 0,51 | 0,31 | 0,52 |
| parlama (Tip-4) | 1,77 | 0,63 | 1,20 |
| yüksek gürültü | 0,43 | 0,42 | 0,35 |
| **hedefi geçen** | 6/8 | 5/8 | **8/8** |

## T-VER-01 kabul koşucusu (Ahmed'in `verification.m02_harness`, 10 saf + 10 eğik/gama çift)
| Motor | Saf büyüme EPE | Diverjans MAE (≤ %5) | Eğik+gama EPE | Toprak sızıntısı | 2. hafta kapıları |
|---|---|---|---|---|---|
| `FarnebackEngine` | 0,073 | %3,8 | 0,35 | 0 | geçti |
| `TVL1Engine` | 0,080 | %8,4 | 0,22 | 0 | diverjans kapısı geçmedi |

Not: Önerilen TV-L1 kayma hatasında en iyisi ama diverjans hatası %5'in üstündeydi. 5. haftada
Ahmed'in M01 akış öncesi yumuşak arka plan nötrlemesiyle (`neutralize_background_for_flow`) gerçek
Aberystwyth yapraklarında %0,81'e indi (bkz. `docs/Hafta5_Uctan_Uca_MVP_ve_Ara_Savunma_Raporu.md`).
Tüm sonuçlar yapay veriden; gerçek yaprak verisinde tekrar ölçülecek.

## Hafta 8: bileşen deneyi (rapor Tablo 6.2, M01 → M02 → M03 zinciri, 48 yapay çift)
Tek komut: `python scripts/m02_bilesen_deneyi.py`. Ayrıntı: `docs/Hafta8_M02_Bilesen_Deneyi_AhmetEren.md`.

| Satır | Büyüme hızı hatası % (ort. / ortanca, F03 ≤ 5) | F03'ü geçen | Süre p95 sn |
|---|---|---|---|
| EXP-0 (Farnebäck, hepsi kapalı) | 29,3 / 29,2 | 0/48 | 0,02 |
| ABL-1 (TV-L1 + toprak maskesi) | 107,2 / 20,1 | 1/48 | 8,35 |
| ABL-2 (+ ışık dengeleme) | 18,7 / 12,5 | 8/48 | 8,45 |
| ABL-3 (+ örtüşme maskesi) | 16,2 / 9,7 | 8/48 | 13,27 |
| TAM (ABL-3 + kaba-ince + parlama + toprak takası) | 11,4 / 5,6 | 22/48 | 1,42 |

Gölge, parlama ve örtüşme senaryolarında TAM hâlâ F03'ü geçmiyor; nedenleri belgede.

## Hafta 9: gerçek veride deneme (KOMATSUNA, 5 bitki, 295 çift) ve tek komutla tablolar
`python scripts/m02_gercek_veri.py`, tüm tablolar: `python scripts/m02_sonuc_tablolari.py`.
Ayrıntı: `docs/Hafta9_M02_Gercek_Veri_ve_Sonuc_Tablolari_AhmetEren.md`.

| Satır | Maske taşıma IoU (sıfır akış 0,840) | Alan büyümesiyle r | Süre p95 sn |
|---|---|---|---|
| TAM (TV-L1) | 0,880 | 0,52 | 1,18 |
| TAM (Farnebäck) | 0,923 | 0,85 | 0,25 |

Bu veride (düşük çözünürlük, düz yaprak) Farnebäck daha iyi; yöntem seçimi veriye bağlı.
