# M01 Veri Hattı, Çapraz Doğrulama (T-VER-01), Ablasyon ve Masaüstü Arayüz (PC GUI v2): Final Raporu İçin Özet (Ahmed Taha Özpınar)

Bu doküman, birleştirilmiş 10. hafta final teknik raporundaki kendi bölümlerim ve sistem entegrasyonu katkılarım için hazırlanmıştır. Proje Raporu Bölüm 8.1 ve 10 haftalık uygulama planına göre görevlerim:

- **M01 Veri Hattı, Ön-İşleme, Çoklu-Modalite ROI Segmentasyonu ve Hizalama** (birincil modül, `src/m01/`);
- **M02 Optik Akış için Çapraz Doğrulama (`T-VER-01` ve `T-VER-01-4D`)** (`src/verification/synthetic_simulator.py`, `m02_harness.py`, `scene_flow_4d.py`);
- **Sistem Entegrasyonu, Deney Çatısı ve Masaüstü Arayüz (`PC GUI v2`)**: Uçtan uca `M01 → M02 → M03 → M04` 4B boru hattı, `R03/R04/R05/R06` B–C planları, Rapor Tablo 6.2 gerçek yaprak dokulu kontrollü ablasyon (`EXP-0`, `ABL-1..4`, `ABL-4-DIS`), 4 uluslararası veri grubunda sıfır-ayar genelleme, `Tip-1..4` kök neden hata analizi, `F05` CLI–GUI `%100 SHA-256` eşliği, `S1–S8` beklenmedik girdi stres bataryası (`Q02`), eşzamanlı `F01–Q02` kabul kapısı ve **2-Fazlı Wageningen NPEC Kinoa + Wikimedia *Fittonia* Canlanma** dağılım-dışı harici doğrulaması (`src/verification/`).

Ayrıntılı haftalık teslimat belgeleri `docs/Hafta1_*`–`docs/Hafta9_*` altındadır. Tüm kabul ve stres sonuçları tek komutla yeniden üretilir:

```powershell
.\.venv\Scripts\python.exe scripts/evaluate_week9_acceptance_and_stress.py
.\.venv\Scripts\python.exe scripts/launch_week9_pc_gui.py
```

---

## 1. M01'in Görevi ve Sözleşme Sınırları

`M01` katmanı, farklı kamera, çözünürlük, modalite (`RGB`, `4B RGB-D`, `NGB`, tek-kanallı `NIR`) ve örnekleme aralıklarına (`15 dk`, `4 sa`, `24 sa`) sahip ham zaman-atlamalı görüntü çiftlerini tek bir standart şemaya ve güvenilir tensör sözleşmesine (`RawFramePair → M01Output`) dönüştürür. Hiçbir gece karesi, aşırı pozlanmış kare, farklı çözünürlüklü kare veya `< %1` alanlı boş saksı/fide sonraki `M02` akış motoruna sessizce aktarılmaz; yapılandırılmış hata koduyla (`ERR_INVALID_FRAME`, `ERR_CORRUPT_INPUT`, `ERR_RESOLUTION_MISMATCH`) şeffaf biçimde yalıtılır.

### Veri Sızıntısız Bölme ve Standart Şema (`data/splits/`)
- **Plant-ID Disjoint Split (`src/m01/splitter.py`):** Aynı fiziksel bitkinin farklı saatlerdeki veya farklı kamera açılarındaki (`0°` / `90°`) karelerinin hem geliştirme (`dev`) hem doğrulama/test (`val` / `test`) kümelerine düşmesi engellenmiştir (`%60 dev / %20 val / %20 test`). Hiperparametreler yalnızca `dev` kümesinde sabitlenmiş, `test` kümesine bakılarak eşik değiştirilmemiştir.
- **Standart Dizin Şeması (`src/m01/schema.py`):** Tüm veri setleri `data/processed/{dataset}/{plant_id}/` altında `rgb_XXXX.png`, opsiyonel `depth_XXXX.png` (`16-bit mm`), opsiyonel `mask_XXXX.png` ve `timestamps.csv` biçimine dönüştürülür.
- **9. Hafta Yetim Maske (`mask_0006.png`) Kök Neden Düzeltmesi:** 9. hafta kabul koşusunda `Aberystwyth test mIoU` değerinin `0.8971`'e düştüğü saptanmış; `write_standard_plant_sequence` fonksiyonunun hedef klasördeki eski dönüştürmeden kalan `mask_0006.png` dosyasını silmeden üzerine yazdığı keşfedilmiştir. Yazım öncesi eski kare/maske temizliği eklenip regresyon testi (`test_write_standard_plant_sequence_removes_stale_files`) yazıldıktan sonra `Aberystwyth test mIoU` gerçek değeri olan **`0.9364`** düzeyine dönmüştür.

---

## 2. M01 Yöntemi, Çoklu-Modalite Boru Hattı ve ADR / Risk Kanıtları

| Adım / Karar | Ne Yapılıyor | Sayısal Kanıt ve Gerekçe | Hafta |
|---|---|---|---|
| **Speküler parlama yamama (`Tip-4`)** | `R, G, B ≥ 250` doygun pikseller Telea *inpainting* ile komşu yaprak dokusundan doldurulur (`preprocessing.py`) | Parlama bölgesi `EPE`: `0.9660 → 0.6104 px` (`-%36.8`) | 1, 8 |
| **RGB ROI (`ExG + CIE L*a*b*`) & `Tip-2` yosun eleme** | `%70 ExG + %30 LAB` yeşillik skoru + Otsu + klorofil bekçisi (`G > 1.04R, 1.08B`) + bağlı bileşen/merkez Öklid kısıtı | Toprak yosunu `%100` reddedildi (`mIoU: 0.8031 → 0.9606`); boş saksılar `0` çökmeyle ayrıldı | 1, 2, 8 |
| **NGB Yan-Görünüm Mısır ROI** | `NDVI_NGB = (NIR − B) / (NIR + B) ≥ 0.22`, `min_nir ≥ 42`, üst `%12` LED raf kesimi (`drought_pipeline.py`) | 18 Ekim akşam ışık kaymasında Otsu çökmesi önlendi; Zenodo `10991581` `10` gün `HTTP-Range` ile bellek içi işlendi | 7 |
| **ChronoRoot `NIR` Agar Polarite Çözümü** | Arkadan aydınlatmalı agar plakalarında `fg_ratio > 0.45` ters polarite tespiti + yerel arka plan zarfı (`local_bg − blur`) | Parlak agar jelinin (`%65.6`) yaprak sanılması çözüldü; aktif `2` test plakasında Green uyumu **`%99.10`** | 8 |
| **Mikro-Titreme Telafisi (`R05`)** | Bitki maskesi dışındaki durağan saksı/toprakta `ECC` (`ORB+RANSAC` yedekli); mısırda üst LED rafı faz korelasyonu | `1.9503 px` kamera kayması **`0.1285 px`**'e indi (**`-%93.41`**); durağan toprak akışı `1.446 → 0.097 px` | 3, 7 |
| **Çift Aşamalı ROI + `2 px` Erozyon (`ADR-01`)** | Akış öncesi `5 px` Gauss geçişli yumuşak toprak nötrleme (`neutralize_background_for_flow`) + akış sonrası `2 px` sınır erozyonu | Sınır diverjans RMSE **`-%64.77`** (`≥ %40` eşiği geçti); `TVL1Engine` Aberystwyth `MAE`: `%8.4 → %0.81` | 3, 5 |
| **Işık Normalizasyonu (`F01`)** | Arka plan toprağına çıpalı gama/kazanç + sınır-korumalı `LAB` Retinex & `CLAHE` (`clipLimit=1.8`) | Yapay gama (`γ = 1.38`) altında parlaklık sapması **`%0.178`** (`≤ %5.0` eşiği geçti) | 2, 3, 9 |
| **Adaptif Adım (`ADR-02 / R02`)** | `select_adaptive_stride_k` hareketi `1.0–4.0 px` bandına taşır | Aberystwyth `15 dk` (`k=1`) `SNR = 1.98x (< 2.0)` → `k=4` (`1 sa`) `7.09x`, `k=8` (`2 sa`) **`13.72x`** | 3 |
| **4B Derinlik Temizliği & Çıpalama (`ADR-03`)** | `Z ≤ 0` delik + `3 px` *flying-pixel* erozyonu, metrik `RANSAC` düzlemi, durağan arka plan En Küçük Kareler çıpalama + `24 sa` eş-faz | Ölçek/ofset kaymalı derinlik `RMSE`: `243.23 → 1.68 mm` (`< 1.8 mm`); `12.38 sa` gece boşluğu `24 sa` eş-faz ile aşıldı | 3, 4 |

### Gerçek Benchmark Verilerinde `F01` Segmentasyon ve Işık Normalizasyonu Sonuçları

| Veri Kümesi & Bölme | Bitki / Kare Sayısı | Ortalama `mIoU` (`≥ 0.92`) | Gama Parlaklık Sapması (`≤ %5.0`) | Not |
|---|---|---|---|---|
| **KOMATSUNA (`DEV / VAL / TEST`)** | `5` bitki / `300` RGB-D kare | **`0.9223`** (`dev: 0.9249`, `val: 0.9244`, `test: 0.9133`) | **`%0.612`** | `p01` sol kenar yeşil su borusu (`Tip-2`) test sızıntısı yapmamak için değiştirilmeden raporlandı |
| **Aberystwyth (`DEV / VAL / TEST`, Sıfır-Ayar)** | `20` saksı / `140` ROI karesi | **`0.9420`** (`dev: 0.9419`, `val: 0.9507`, **`test: 0.9364`**) | **`%0.072`** | Hiçbir eşik değiştirilmeden sıfır-ayar çapraz aktarımı; boş saksılar `0` çökmeyle elendi |
| **Birleşik Nihai `TEST` (`F01` Kabul Kapısı)** | Ayrılmış `test` bölmeleri | **`0.9306`** (**GEÇTİ**) | **`%0.178`** (**GEÇTİ**) | `week9_f01_q02_acceptance_matrix.csv` |

---

## 3. Çapraz Doğrulama (`T-VER-01` / `T-VER-01-4D`), `R06` ve Tablo 6.2 Ablation Study

### 3.1 Merkez-Odaklı Sentetik Doğrulama (`T-VER-01` ve `T-VER-01-4D`)
Gerçek yapraklarda piksel bazlı gerçek hız bilinmediğinden, yaprak kütle merkezi `x_c = (x_c, y_c)` etrafında doğrusal radyal genişleme `x' = x_c + (1 + α)(x − x_c)` (analitik diverjans `∇ · V = 2α ∈ {0.02, 0.05, 0.10}`), `4°–5°` eğilme/dönme ve gama bozulması uygulayan `500` çiftlik simülatör (`src/verification/synthetic_simulator.py`) geliştirilmiştir:

- **Analitik Jacobian + WLS Öz-Doğrulaması:** `500` sentetik rozette `MAE = %0.425`, `500` gerçek KOMATSUNA yaprağında `MAE = %0.817` (`≤ %5.0`).
- **`T-VER-01-4D` Perspektif & Eğim Kurtarma (`scene_flow_4d.py`):**
  - Saf `14 mm` sarkma + `%5` büyümede ham 2B hata **`%107.60`** (sahte küçülme) → 4B (`Lagrangian Δz + RANSAC cos θ`) ile **`%1.40`**.
  - `15°` yaprak eğilmesi + `%5` büyümede ham 2B hata **`%70.09`** → 4B ile **`%1.53`**.
  - Birleşik `10 mm` sarkma + `12°` eğilme + `%5` büyümede ham 2B hata **`%121.68`** → 4B ile **`%1.89`** (Tablo 6.2 testinde **`%1.08`**).
- **Poligonal B-Spline Green Teoremi (`F03`):** Gerçek `KOMATSUNA` ve `Aberystwyth` dizilerinde periyodik kübik B-spline sınır integrali ile alan kuadratürü uyumu **`%97.94 – %99.37`** (`≥ %95.0`).

![B-Spline Poligonal Green Teoremi Doğrulaması](gorseller_final/1_mvp_green_dogrulama.png)

### 3.2 Rapor Tablo 6.2 Kontrollü Ablation Study (`EXP-0`, `ABL-1..4`, `ABL-4-DIS`)
Ayrılmış `test` bölmeleri (`Aberystwyth test`, `KOMATSUNA test: komatsuna_p01`, `seed = 42`, `%95` Bootstrap GA) üzerinde her bileşenin katkısı ayrı ayrı ölçülmüştür:

| Deney Kodu | Motor | `B1` ROI | `B2` Retinex | `B3` Örtüşme | `B4` 4B | Gama+Eğilme `EPE [px]` | Div. `MAE [%]` | Toprak Sahte Div. Düşüşü | `Tip-1` Örtüşme `MAE` | 3B Sarkma+12° `MAE` | Kuraklık `ΔSaat` / `F1` | `1024px` `p95 [sn]` |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **`EXP-0`** | `Farnebäck` | Kapalı | Kapalı | Kapalı | 2B | `5.947` | `%57.76` | `%0.0` | `%49.77` | `%121.58` | `+56 sa` / `0.915` | `0.167` |
| **`ABL-1`** | `TV-L1` | **Açık** | Kapalı | Kapalı | 2B | `10.198` | `%67.60` | **`%100.0`** | `%3.07` | `%121.58` | `+28 sa` / `0.591` | `0.323` |
| **`ABL-2`** | `TV-L1` | **Açık** | **Açık** | Kapalı | 2B | **`0.530`** | **`%4.86`** | **`%100.0`** | **`%1.61`** | `%121.58` | `+28 sa` / `0.591` | `0.402` |
| **`ABL-3`** | `TV-L1` | **Açık** | **Açık** | **Açık** | 2B | **`0.530`** | **`%4.39`** | **`%100.0`** | **`%1.85`** | `%121.58` | `+28 sa` / `0.591` | `0.783` |
| **`ABL-4 (Tam 4B)`** | **`TV-L1 + 4B`** | **Açık** | **Açık** | **Açık** | **4B** | **`0.530`** | **`%4.39`** | **`%100.0`** | **`%1.85`** | **`%1.08`** | **`+56 sa` / `0.951`** | **`0.771`** |
| **`ABL-4-DIS`** | **`R03 DIS + 4B`** | **Açık** | **Açık** | **Açık** | **4B** | **`0.223`** | **`%3.57`** | **`%100.0`** | `%25.48` | **`%1.08`** | **`+56 sa` / `0.951`** | **`0.316`** |

> **Ahmet Eren'in Bileşen Deneyi ile Tamamlayıcılık:** Yukarıdaki tablo gerçek Aberystwyth yaprak dokusu ve 4B RGB-D derinliği üzerinden `B1–B4` katkısını ölçerken; Ahmet Eren'in Hafta 8 bileşen deneyi (`48` prosedürel çift, `6` senaryo) `M01 → M02 → M03` zincirinin tamamını ölçmektedir (`EXP-0 %29.3 → ABL-3 %16.2 → TAM ort. %11.4 / ortanca %5.6`). Her iki deney de aynı temel bulguyu teyit eder: `B2` (ışık normalizasyonu) olmadan `TV-L1` aydınlatma değişiminde çöker; `B1 + B2 + B3` birlikte çalışınca hata dramatik biçimde düşer.

![Tablo 6.2 Kontrollü Ablation Study Grafiği](gorseller_final/2_tablo62_ablasyon_grafik.png)

### 3.3 `R06` Yoğun Örtüşme (`> %40` Alan) ve Kanopi Doygunluğu Çözümü
- **Yoğun İki-Lob Örtüşme (`8` `Aberystwyth test` çifti):** `TV-L1` güvensiz alanı `%44.55 > %40` olarak yakalamış, Ahmet Eren'in `PR #6` `soft` güveni ikili `B3`'e göre hatayı düşürmüş (`%29.94 → %27.53`) ve `R06` B+C Planı (`Yaprak Ucu/Üst Lob + IQR Budanmış Medyan`) toplam diverjans hatasını **`%25.11 → %13.80` (`-%45.04`)** seviyesine indirmiştir. Aynı testte `Farnebäck` (`+%38.66`) ve `R03 DIS` (`+%88.66`) yerel sızıntı yaptığı için yoğun örtüşmede `TV-L1 + R06` seçimi bilimsel olarak doğrulanmıştır.
- **Kanopi Doygunluğu (`komatsuna_p03`):** Geç evre saksı platosu (`oran = 0.4718 < 0.55`) tespit edilerek `R06` ile `F1` skoru `0.0625 → 0.8158` (`+64.0 sa` erken tespit) düzeyine yükseltilmiş, doygun kontrolde oluşan `5` yanlış alarm şeffaf biçimde raporlanmıştır.

---

## 4. Dört Uluslararası Benchmark Grubunda Genelleme ve Harici Doğrulama (2-Fazlı NPEC Kinoa & *Fittonia*)

### 4.1 Dört Benchmark Grubunda Sıfır-Ayar Çapraz Genelleme (`test` Bölmeleri)

| Benchmark Grubu | Modalite & Örnekleme | Ayrılmış `TEST` Kapsamı | Kinematik / Erken Tespit Çıktısı | Poligonal Green (`≥ %95`) | Çökme (`Q02`) |
|---|---|---|---|---|---|
| **1. Aberystwyth Leaf** | `RGB` (`Δt = 0.25 sa` + `24 sa` eş-faz) | `3` aktif saksı (`pot_09, 11, 12`) | `24 sa` eş-faz büyümesi: `+0.0033 .. +0.0058 sa⁻¹` | **`%97.94`** | **`0`** |
| **2. KOMATSUNA RGB-D** | `4B RGB-D` (`Δt = 4.0 sa`) | `komatsuna_p01` (`51` adım) | 4B büyüme `+0.0143 sa⁻¹`; **`F04 = +56.0 sa (F1 = 0.9508)`** | **`%99.35`** | **`0`** |
| **3. OPPD & Zenodo `10991581` Mısır** | `RGB` & `NGB` Yan-Görünüm (`Δt = 24.0 sa`, `γ = 0`) | `2` `OPPD` + `p02_drought` vs `p03_control` | Gerçek mısırda renk alarmından **`+6 gün (+144.0 sa)`** erken tespit | **`%98.61`** | **`0`** |
| **4. ChronoRoot 2.0** | Tek-kanallı `NIR` (agar plakası) | `3` plaka (`rpi15_cam2`, `rpi7_cam1`, `rpi7_cam3`) | Aktif `2` fide plakası işlendi; `rpi7_cam3` `< %0.1` alan fail-safe atlandı | **`%99.10`** | **`0`** |

### 4.2 Harici (Dağılım-Dışı) Açık Veri Doğrulaması: 2-Fazlı Wageningen NPEC Kinoa (`DOI: 10.1093/jxb/erag358`) & *Fittonia* Canlanması
Projedeki 4 benchmark grubundan tamamen bağımsız iki açık veri seti için otomatik indirici ve genel amaçlı fotoğraf/video aktarıcı (`src/verification/external_validation.py`, `scripts/import_external_plant_data.py`) geliştirilmiştir. Sistem hiç görmediği bu türlerde sıfır parametre ayarıyla hem **sağlıklı büyüme → kuruma geçişinde** (`24` gün, `2022-12-23 .. 2023-01-15`) hem de **sulama sonrası turgor canlanmasında** (`3.5 sa`, Wikimedia Commons *Fittonia albivenis*, `CC BY-SA 3.0`) sınanmıştır (`outputs/external_validation/external_validation_report.json`):

| Harici Seri | Fiziksel Gözlem (2-Fazlı Kuruma / Canlanma) | Motor | Geçerli / Atlanan | Green Uyumu | Tepe `Φ_stres` | İlk Kalıcı Alarm (`≥ 1.65`) | Kontrol / Canlanma Yanlış Alarmı | `CLI == GUI SHA-256` |
|---|---|---|---|---|---|---|---|---|
| **Pasto 2-Fazlı** (`p13` Kurak vs `p09` Kontrol, `24` gün) | Faz 1: **`+%71.8`** büyüme (`0` alarm, ilk `10` gün) → Faz 2: **`-%16.5`** büzülme; kuru doku `%3.51 → %12.75` | **`TV-L1`** | `20 / 3` | **`%99.45`** | **`3.82`** | **`288.0 sa`** (`12.` gün, sararma öncesi) | **`0`** (`p09` kontrol) | **`%100`** |
| **Pasto 2-Fazlı** (`p13` vs `p09`) | aynı 2-fazlı geçiş | `R03 DIS` / `Farnebäck` | `20 / 3` | `%99.08` / `%98.96` | `2.69` / `3.30` | Tekil zirve *(N=2 altı)* | **`0`** | **`%100`** |
| **Bastille 2-Fazlı** (`p51` Kurak vs `p38` Kontrol, `24` gün) | Faz 1: **`+%40.0`** büyüme (`0` kalıcı alarm) → Faz 2: **`-%21.3`** büzülme; kuru doku `%2.61 → %11.78`; `p38` hiç kurumayan kontrol `7.4×` yeşil alan (`27.5k → 202.5k px`) | **`TV-L1`** | `23 / 0` | **`%99.41`** | **`12.68`** | **`528.0 sa`** (`22.` gün) | **`0`** (`p38` kontrol) | **`%100`** |
| **Bastille 2-Fazlı** (`p51` vs `p38`) | aynı 2-fazlı geçiş | `Farnebäck` / `R03 DIS` | `23 / 0` | **`%99.59`** / `%99.44` | `14.39` / `5.15` | **`528.0 sa`** / Tekil zirve | **`0`** | **`%100`** |
| ***Fittonia albivenis*** (Wikimedia, `3.5 sa` sulama canlanması) | Solmuş yaprakların sulama sonrası hızla dikleşmesi (negatif kontrol) | **`TV-L1`** / `Farnebäck` | `18 / 0` | `%92.76`* / `%96.28` | **`1.28`** / `1.99` | **`Yok`** (`0` yanlış) / `0.58 sa` *(Farnebäck yanlış alarm)* | **`TV-L1: 0`** | **`%100`** |

*\*Not: `Fittonia` yapraklarındaki beyaz mozaik damarlar erken karelerde iç alt-kontur bölünmesi yarattığı için ortalama Green uyumu (`%92.76`, orta karelerde `%99.5`) şeffaf biçimde ayrı raporlanmıştır; hızlı dikleşme hareketinde `Farnebäck`'in `0.58 sa`'te yanlış alarm üretmesine karşın birincil `TV-L1` motorunun `0` yanlış alarm vermesi elastik akışın üstünlüğünü ayrıca kanıtlar.*

![Wageningen NPEC Kinoa 2-Fazlı Harici Kuraklık Doğrulama Paneli](gorseller_final/6_harici_npec_kinoa_kanit.jpg)

---

## 5. Giydirilmiş `PC GUI v2` (`F05`), `Q01` HD Gecikme ve `Q02` Dayanıklılık

Sinan Kabak'ın `src/m04/base.py` (`ExperimentReporterBase`) sözleşmesini uygulayan `DesktopAnalysisSession` ve giydirilmiş minimalist 2 sekmeli `Tkinter` arayüzü (`src/verification/week9_pc_gui_and_acceptance.py`, `scripts/launch_week9_pc_gui.py`), 4 benchmark grubu + 2-fazlı harici NPEC Kinoa + hiç kurumayan sağlıklı kontrol + *Fittonia* sulama canlanma serilerini ve 3 akış motorunu (`Farnebäck`, `TV-L1`, `R03 DIS`) tek pencerede sunar:

- **`F05` `%100 CLI == GUI SHA-256` Eşliği:** `komatsuna_p01` üzerinde 3 motorun tamamında (`Farnebäck`, `TV-L1`, `R03 DIS`), 4 benchmark grubunun hazır serilerinde ve `8/8` harici NPEC Kinoa & *Fittonia* koşusunda CLI ve GUI JSON/CSV çıktıları bit-bit özdeştir.
- **`F05` Uçtan Uca `Tkinter` Çizim Süresi (`40` kare, `80` geçiş, `≤ 200 ms`):** Yalnızca önbellek erişimi `p95 = 0.097 ms`; gerçek `tk.Tk()` penceresinde uçtan uca widget çizimi **`PIL.ImageTk` ile `p95 = 20.20 ms`**, Pillow kurulu olmayan makineler için sıfır-bağımlılıklı **`stdlib_PPM_P6` ile `p95 = 27.12 ms`** (`≤ 200 ms` hedefinin `~7–10×` altında).
- **`Q01` `1024×1024` HD Gecikmesi (`≤ 1.80 sn/çift`, `Intel Core i7-13700HX`, Windows 11):** `≥ 768 px` karelerde izole edilen `256`-girişli LUT ve `0.5×` piramit hızlandırmasıyla **`TV-L1: 1.201 sn`**, **`Farnebäck: 1.224 sn`**, **`R03 DIS: 1.246 sn`** (`< 768 px` sonuçları bit-bit korunmuştur).
- **`Q02` Dayanıklılık (`0` Çökme):** `S1–S8` 8-senaryolu stres bataryası **`8/8 GEÇTİ`** (eksik `timestamps.csv`, dizi ortası `0`-bayt/bozuk PNG yalıtımı, karanlık + LED aşırı pozlama, `6 sa` boşluk + karışık zaman damgası, dizi ortası `320×240` farklı çözünürlük, kare olmayan `RGB-D` + delik onarımı, odak bulanıklığı + yosun, `NaN/Inf` güvenlik duvarı). Ek olarak Sinan Kabak'ın yazdığı `tests/test_m01_capraz_sinan.py` çapraz sınır testlerinde `M01` **`12/12`** geçmiştir.
- **Eşzamanlı Kabul Matrisi (`7/7 GEÇTİ`):** `F01`, `F02`, `F03`, `F04`, `F05`, `Q01` ve `Q02` eşiklerinin tamamı ayrılmış `test` bölmelerinde (`seed = 42`) eşzamanlı olarak sağlanmıştır.

![PC GUI v2 Giydirilmiş 4-Panel Arayüzü](gorseller_final/4_pc_gui_v2_arayuz.png)

![F01-Q02 Kabul Matrisi ve Uçtan Uca Gecikme Özeti](gorseller_final/5_f01_q02_kabul_ve_gecikme.png)

---

## 6. Şeffaf Sınırlar ve Yeniden Üretim Komutları

- **Gizlenmeyen Sınır Vakaları:** (1) `komatsuna_p01` (`TEST`) sol kenarındaki parlak yeşil hidroponik su borusu (`mIoU = 0.9133`, test sızıntısı yapmamak için değiştirilmedi); (2) `komatsuna_p03` geç evre saksı doygunluğu (`R06` sonrası `F1 = 0.8158`, doygun kontrolde `5` uyarı); (3) `maize_t01_p04` sağ kadrajdan taşan yapraklar; (4) `ChronoRoot rpi7_cam3` `< %0.1` fide alanlı `2` adımın `M01` fail-safe ile atlanması; (5) `NGB` kameraya standart RGB `ExG` verildiğinde kırmızı kanal `NIR` olduğu için `camera_mode="NGB"` seçilmesi gerekliliği.
- **Tüm Depo Test Durumu:** `.\.venv\Scripts\pytest.exe` → **`188 passed, 1 xfailed`** (`0` hata; tek `strict xfail` Ahmet Eren'in `test_m03_accuracy.py` içindeki bilinen `M02` zincir sınırıdır).

| Amaç | Komut | Temel Çıktı |
|---|---|---|
| Tüm birim, çapraz ve kabul testleri | `.\.venv\Scripts\pytest.exe` | `188 passed, 1 xfailed` |
| `F01–Q02` kabul kapısı & `S1–S8` stres | `.\.venv\Scripts\python.exe scripts/evaluate_week9_acceptance_and_stress.py` | `outputs/week9_gui_acceptance/` |
| Giydirilmiş `PC GUI v2` canlı açılış | `.\.venv\Scripts\python.exe scripts/launch_week9_pc_gui.py` | Etkileşimli masaüstü penceresi |
| Tablo 6.2 ablasyon & `Tip-1..4` hata analizi | `.\.venv\Scripts\python.exe scripts/evaluate_week8_ablation_and_errors.py` | `outputs/week8_ablation_gui/` |
| Harici 2-fazlı Kinoa & *Fittonia* doğrulaması | `.\.venv\Scripts\python.exe scripts/import_external_plant_data.py --fetch-npec-quinoa` | `outputs/external_validation/` |
| Özel fotoğraf/video içe aktarma | `.\.venv\Scripts\python.exe scripts/import_external_plant_data.py --input <YOL> --out-dir <HEDEF> --dt-hours 1.0 --run-check` | Standart `M01` şeması + özet |
| 10. Hafta canlı savunma notları | `docs/Hafta10_M01_ve_Sistem_Final_Savunma_Notlari_AhmedTahaOzpinar.md` | Canlı demo & kod değişikliği kartları |
