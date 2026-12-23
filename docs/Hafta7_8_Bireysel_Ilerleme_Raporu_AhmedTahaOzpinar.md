# 7. ve 8. Hafta Bireysel Çalışma ve İlerleme Raporu — Ahmed Taha Özpınar

**Proje:** Zaman-Atlamalı (Time-Lapse) Görüntü Dizilerinde Elastik Optik Akış ve Kinematik Alan Analizi ile 4B Bitki Büyüme Dinamiği ve Erken Stres Tespiti  
**Ekip Üyesi & Rolü:** Ahmed Taha Özpınar (`M01` Veri Hattı & Ön-İşleme, Çapraz Doğrulama, `R04–R06` Deney Çatısı, Tablo 6.2 Ablasyon ve `F05` CLI-GUI Köprüsü / Entegrasyon)  
**Kapsam:** 7. Hafta (*6–7. Hafta Kilometre Taşı 2. İterasyonu*) ve 8. Hafta (*8–9. Hafta Kilometre Taşı 1. İterasyonu*)  
**Toplam Çalışma Süresi:** `31 saat` (7. Hafta: `15 saat`, 8. Hafta: `16 saat`)  
**Depo Otomatik Test Durumu:** `.\.venv\Scripts\pytest.exe` -> **`113 / 113 passed`** (`0` hata)

---

## Yönetici Özeti: Commit ve Trello İş Kartları Tablosu

| Hafta | Trello Kartı | Dal / Commit | Değişiklik Boyutu | Süre | Kısa Başlık |
|---|---|---|---|---|---|
| **7. Hafta** | İş Kartı 1 (`#15`) | `main` / `1eca4e2` | 4 dosya (`+487 / -14`) | 7 sa | Gerçek Zenodo `10991581` yan-görünüm mısır `NGB` veri hattı ve `R05` üst-raf hizalama |
| **7. Hafta** | İş Kartı 2 (`#16`) | `main` / `d16c8bb` | 5 dosya (`+1552`) | 8 sa | `R06` yoğun örtüşme/kanopi doygunluğu B-C planı, `PR #5`/`PR #6` çapraz doğrulama ve gerçek yaprak bileşen merdiveni |
| **8. Hafta** | İş Kartı 1 (`#17`) | `main` / `22c36ee` | 3 dosya (`+958`) | 8 sa | Rapor Tablo 6.2 ablasyon (`EXP-0`, `ABL-1..4`), 4-grup sıfır-ayar çapraz genelleme, `ChronoRoot NIR` ve `Tip-1..4` hata analizi |
| **8. Hafta** | İş Kartı 2 (`#18`) | `main` / `b76f57d` | 7 dosya (`+1202 / -9`) | 6 sa | `F05` Tkinter masaüstü PC GUI, `CLI-GUI SHA-256` eşliği ve `M04` fail-safe hata güvenliği |
| **8. Hafta** | İş Kartı 3 (`#19`) | `ahmedtaha/hafta8-capraz-bakim` / `d6aa33e` | 28 dosya (`+273 / -78`) | 2 sa | Windows UTF-8/yol uyumluluğu, testlere doğrudan çalıştırma bloğu, `24 sa` gece boşluğu şeridi ve Trello doküman düzenlemeleri |

---

## 1. 7. Haftada Yapılan Çalışmalar (15 Saat)

### 1.1 Gerçek Zenodo `10991581` Yan-Görünüm Mısır `NGB` Veri Hattı ve `R05` Üst-Raf Hizalama (`#15` — `1eca4e2`)

- **Çözülen Sorun:** `plantvision.unl.edu/dataset` (`UNL-CPPD`) portalı `HTTP 404` döndürdüğü için 6. haftada sentetik yan-görünüm serisinde doğrulanan sarkma analizinin gerçek veriye taşınması gerekiyordu. Rapor Bölüm 2.1 Grup 3 açık arşiv stratejisi uyarınca **NC State / Zenodo `10991581` (`Maize-Drought-Stress-Dataset-Raw`, Trial 001)** gerçek yan-görünüm mısır kuraklık serisine (`4` mısır × `10` gün, `2020-10-14 .. 2020-10-23`, `Δt = 24.0 sa`, Nyquist `γ = 0`) geçildi.
- **Geliştirilen Kodlar:**
  - `scripts/prepare_datasets.py`: `17 GB` boyutundaki ham arşivi diske indirmeden `_HTTPRangeStream` (`HTTP 206` parçalı okuma) ile günlük tarama duraklarını bellek içinde çekip faz korelasyonlu şerit panorama oluşturan `download_and_convert_zenodo_maize_sideview` ve `_stitch_maize_strip_panorama_in_memory` fonksiyonları eklendi. Kadraja gölge/anomali girmesine karşı alan (`0.015–0.38`) ve ortalama parlaklık (`>= 35.0`) tabanlı `Q02` kalite kontrolü ile `±40` komşu durak telafisi kuruldu.
  - `src/m01/drought_pipeline.py` ve `src/m01/__init__.py`: Kırmızı kanalı yakın kızılötesi (`NIR`) taşıyan `NGB` (`R=NIR, G, B`) kameralarda `18 Ekim` akşam oturumu aydınlatma kaymasının Otsu eşiklemesini bozmasını önlemek için sabit fiziksel `NDVI_NGB = (NIR - B) / (NIR + B) >= 0.22` ve `min_nir_intensity >= 42.0` eşikli, üst `%12` (`top_shelf_cut_ratio = 0.12`) LED lamba rafını maskeden kesen `segment_ngb_maize_roi` fonksiyonu yazıldı. Üst sabit raftan faz korelasyonuyla alt-piksel hizalama yapan `align_sideview_top_shelf_subpixel` (`R05`) ve `compute_sideview_leaf_droop_series(..., camera_mode="NGB", compute_optical_flow_droop=True)` akışı eklendi.
  - `data/splits/maize_sideview_real_split.json`: Veri sızıntısız bölme manifestosu oluşturuldu; merkez güvenilir çift (`maize_t01_p02_drought` vs `maize_t01_p03_control`) ayrılmış `test` bölmesine alındı, sağ kadraj kenarından yaprak taşması yapan `maize_t01_p04` ise şeffaf sınır vakası olarak ayrıldı.

#### Gerçek Zenodo `10991581` Mısır Çapraz Doğrulama Sonuçları (`PR #5` — Sinan Kabak `src/m03/stres.py`)

| Gerçek Mısır Çifti (`Trial001`, `10` Gün, `Δt = 24 sa`) | 10 Günlük Alan Büyümesi (`Kurak / Kontrol`) | Dikey Boy Hızı (`Kurak / Kontrol`) | Yan Sarkma `v_yan` (`Kurak / Kontrol`) | `DIS` Akış Yan Sarkması (`Kurak / Kontrol`) | `M03` Büyüme Alarmı | `M03` Renk/Canlılık Alarmı | Erken Tespit Kazancı (`>= 24 sa`) |
|---|---|---|---|---|---|---|---|
| **`TEST` Merkez Çift (`p02_drought` vs `p03_control`)** | `2.756x` vs **`3.109x`** | `+0.474` vs **`+0.668 px/sa`** | `-0.094` vs `-0.267 px/sa` *(Kurakta `+0.173 px/sa` sarkma farkı)* | `-0.041` vs `-0.164 px/sa` | **Gün 3 (`2020-10-17`)** | Gün 9 (`2020-10-23`) | **`+6 gün (+144.0 sa)` — Geçti** |
| **Kenar Kadraj Sınır Çifti (`p04_drought` vs `p01_control`)** | `2.475x` vs **`4.203x`** | `+0.480` vs **`+0.530 px/sa`** | **`+0.179`** vs `+0.005 px/sa` (**`36x`** sarkma) | **`+0.233`** vs `+0.019 px/sa` | **Gün 2 (`2020-10-16`)** | Yok *(Gün 9'a kadar)* | **`>= +7 gün (+168.0 sa)` — Geçti** |

> **Şeffaflık Notu:** `NGB` kamerada kırmızı kanal `NIR` taşıdığı için standart RGB `ExG` filtresi kullanan yol `NGB` karelerinde `< %1` yeşil alan tespit ederek `M01` fail-safe mekanizmasıyla güvenle atlamış; gerçek mısır doğrulaması doğrudan `camera_mode="NGB"` hattı üzerinden yürütülmüştür.

---

### 1.2 `R06` Yoğun Örtüşme / Kanopi Doygunluğu B-C Planı, `PR #6` Çapraz Doğrulaması ve Gerçek Yaprak Bileşen Merdiveni (`#16` — `d16c8bb`)

- **Geliştirilen Kodlar:** `src/verification/week7_r06_and_maize_validation.py` içinde üst kanopi/yaprak ucu bölgesinde `C^2` sürekli güven ağırlıklı `WLS` (`R06` B-Planı) ile `IQR ∩ %15–%85` budanmış medyan toplayıcıyı (`R06` C-Planı) birleştiren `compute_r06_regional_apex_and_trimmed_kinematics` ve yoğun iki-lob örtüşme üreteci `generate_heavy_multi_leaf_occlusion_pair` fonksiyonları kodlandı. Deney koşucusu `scripts/evaluate_week7_r06_and_real_maize.py`, birim test paketi `tests/test_week7_r06_and_maize.py` (`4/4 passed`) ve teknik rapor `docs/Hafta7_R06_Kanopi_Doygunlugu_ve_Gercek_Misir_Dogrulamasi.md` tamamlandı.

#### Yoğun `Tip-1` Örtüşmede (`> %40` Alan, `8` Çift, `Aberystwyth test`, `seed = 42`) `PR #6` (`binary` vs `soft`) ve `R06` Kıyaslaması

| Akış Motoru | Ort. Güvensiz Alan (`R06 > 0.40`) | `R06` Tetik | Ham Tüm-Maske `MAE [%]` | İkili `B3` `WLS MAE [%]` | `PR #6` Sürekli (`soft`) `WLS MAE [%]` | **`R06` B+C Birleşik `MAE [%]`** | Hata Değişimi (`Ham -> R06`) |
|---|---|---|---|---|---|---|---|
| **`method_a_tvl1`** *(Yöntem A)* | **`0.4455`** | **`8 / 8`** | `%25.11` | `%29.94` | `%27.53` | **`%13.80`** | **`-%45.04` (Belirgin İyileşme)** |
| **`baseline_farneback_full`** *(Tam Farnebäck)* | `0.3678` | `0 / 8` | `%64.21` | `%180.09` | `%181.41` | `%89.04` | `+%38.66` *(Yerel pencere sızıntısı)* |
| **`method_b_r03_dis`** *(R03 DIS)* | `0.2435` | `0 / 8` | `%45.05` | `%174.52` | `%177.71` | `%84.99` | `+%88.66` *(Yama yayılımı sızıntısı)* |

- **Mühendislik Yorumu:** Ahmet Eren Aktaş'ın `PR #6` `confidence_mode="soft"` güncellemesi `TV-L1` üzerinde `binary` moda göre hatayı düşürdü (`%29.94 -> %27.53`) ve `R06` B+C planı toplam diverjans hatasını **`%25.11 -> %13.80 (-%45.04)`** indirdi. `Farnebäck` (`+%38.66`) ve `R03 DIS` (`+%88.66`) motorlarının aşırı zıt kaymada güvenilir sanılan kenar piksellerine sızıntı yapması gizlenmeden raporlanarak yoğun örtüşmede `TV-L1 + R06` seçiminin gerekçesi kanıtlandı.

#### Gerçek Ayrılmış `Aberystwyth test` Yapraklarında 4 Basamaklı Adil Bileşen Merdiveni (`12` Çift, `seed = 42`, `%95` Bootstrap GA)

| Yapılandırma | Birleşik `EPE [px]` (`<= 1.25`, `%95 GA`) | Diverjans `MAE [%]` (`%95 GA`) | `F02` Kabul |
|---|---|---|---|
| `Farnebäck` — Basamak 0 (Ham) | `5.7512` `[5.309, 6.205]` | `%59.55` `[47.70, 68.79]` | Hayır |
| `Farnebäck` — Basamak 1 (+Işık Norm) | `2.0937` `[1.831, 2.340]` | `%16.24` `[10.40, 21.90]` | Hayır |
| **`Farnebäck` — Basamak 3 (+Ön-Hiz. & B3 Tam)** | **`0.5106`** `[0.464, 0.551]` | **`%3.95`** `[3.04, 4.99]` | **Evet** |
| `TV-L1` — Basamak 0 (Ham) | `17.9391` `[17.094, 18.795]` | `%161.57` `[104.84, 228.47]` | Hayır |
| `TV-L1` — Basamak 1 (+Işık Norm) | `4.0364` `[3.337, 4.760]` | `%38.76` `[23.71, 53.29]` | Hayır |
| **`TV-L1` — Basamak 3 (+Ön-Hiz. & B3 Tam)** | **`0.5765`** `[0.514, 0.637]` | **`%5.05`** `[3.07, 7.36]` | **Evet** (`-%96.8` EPE düşüşü) |
| `R03 DIS` — Basamak 0 (Ön-Hiz. Kapalı) | `0.5179` `[0.454, 0.592]` | `%6.97` `[4.74, 9.86]` | Evet |
| **`R03 DIS` — Basamak 3 (Tam + B3)** | **`0.2254`** `[0.208, 0.243]` | **`%3.97`** `[2.80, 5.31]` | **Evet** |

#### `komatsuna_p03` Geç Evre Kanopi Doygunluğu Kurtarma (`R06`)

| Bölme & Bitki | Geç/Erken Kontrol Büyüme Oranı (`< 0.55` Plato) | Hafta 6 (`R06` Öncesi) `F1` / Kazanç | **Hafta 7 (`R06` Sonrası) `F1` / Kazanç** | Kontrol Yanlış Alarmı |
|---|---|---|---|---|
| **`DEV` (`komatsuna_p03`)** | **`0.4718` (Plato Tespit Edildi)** | `F1 = 0.0625` / `0.0 sa` | **`F1 = 0.8158` (`R = 1.000`) / `+64.0 sa`** | `5` *(Doygun kontrol sınırı — şeffaf raporlandı)* |
| **`VAL` (`komatsuna_p02`)** | `0.5545` (Normal) | `F1 = 0.9667` / `+104.0 sa` | **`F1 = 0.9667` / `+104.0 sa`** | **`0`** |
| **`TEST` (`komatsuna_p01`)** | `0.6931` (Normal) | `F1 = 0.9508` / `+56.0 sa` | **`F1 = 0.9508` / `+56.0 sa`** | **`0`** |

---

## 2. 8. Haftada Yapılan Çalışmalar (16 Saat)

### 2.1 Rapor Tablo 6.2 Kontrollü Ablation Study (`EXP-0`, `ABL-1..4`, `ABL-4-DIS`) (`#17` — `22c36ee`)

- **Geliştirilen Kodlar:** `src/verification/week8_ablation_and_error_analysis.py` (`run_table62_ablation_study`) ve `scripts/evaluate_week8_ablation_and_errors.py` ile tüm ablasyon yapılandırmaları aynı ayrılmış `test` bölmeleri, aynı donanım ve sabit `seed = 42` (`1000` yeniden örneklemeli `%95` Bootstrap GA) üzerinde koşturuldu.

| Deney Kodu | Akış Motoru | `B1` ROI | `B2` Retinex | `B3` İleri-Geri | `B4` 4B Derinlik | Gama+Eğilme `EPE [px]` (`%95 GA`) | Diverjans `MAE [%]` (`%95 GA`) | Toprak Sahte Div. Düşüşü | `Tip-1` Örtüşme `MAE [%]` | 3B Sarkma+12° Eğilme `MAE [%]` | Kuraklık Kazanç (`ΔSaat`) / `F1` | `1024px` `p95 [sn]` |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **`EXP-0 (Base)`** | `Farnebäck` | Kapalı | Kapalı | Kapalı | 2B | `5.947` `[5.53, 6.34]` | `%57.76` `[46.07, 66.71]` | `%0.0` (`0.1873`) | `%49.77` | `%121.58` | `+56 sa` / `0.915` | `0.167` |
| **`ABL-1`** | `TV-L1` | **Açık** | Kapalı | Kapalı | 2B | `10.198` `[9.91, 10.48]` | `%67.60` `[43.41, 96.44]` | **`%100.0`** (`0.0000`) | `%3.07` (`-%93.8`) | `%121.58` | `+28 sa` / `0.591` | `0.323` |
| **`ABL-2`** | `TV-L1` | **Açık** | **Açık** | Kapalı | 2B | **`0.530`** `[0.48, 0.58]` | **`%4.86`** `[2.90, 7.18]` | **`%100.0`** | **`%1.61`** (`-%96.8`) | `%121.58` | `+28 sa` / `0.591` | `0.402` |
| **`ABL-3`** | `TV-L1` | **Açık** | **Açık** | **Açık** | 2B | **`0.530`** `[0.48, 0.58]` | **`%4.39`** `[2.35, 6.71]` | **`%100.0`** | **`%1.85`** (`-%96.3`) | `%121.58` | `+28 sa` / `0.591` | `0.783` |
| **`ABL-4 (Tam 4B)`** | **`TV-L1 + 4B`** | **Açık** | **Açık** | **Açık** | **4B** | **`0.530`** `[0.48, 0.58]` | **`%4.39`** `[2.35, 6.71]` | **`%100.0`** | **`%1.85`** (`-%96.3`) | **`%1.08`** (`<= %5`) | **`+56 sa` / `0.951`** | **`0.771`** |
| **`ABL-4-DIS`** *(R03 B-Planı)* | **`R03 DIS + 4B`** | **Açık** | **Açık** | **Açık** | **4B** | **`0.223`** `[0.20, 0.26]` | **`%3.57`** `[2.49, 4.93]` | **`%100.0`** | `%25.48` (`-%48.8`) | **`%1.08`** (`<= %5`) | **`+56 sa` / `0.951`** | **`0.316`** |

- **Bileşen Katkılarının Mühendislik Özeti:**
  - **`B1` (Toprak ROI Maskesi — `EXP-0 -> ABL-1`):** `Scharr` sınır taşmasını dışlamak için erode edilmiş toprak iç bölgesinde ölçülen sahte diverjans **`%100.0`** düşerek `0.1873 -> 0.0000` oldu. Ancak `B2` kapalıyken `TV-L1`'in gama bozulmasına duyarlı kalıp `EPE = 10.198 px` üretmesi gizlenmeden raporlandı.
  - **`B2` (Retinex/CLAHE — `ABL-1 -> ABL-2`):** `EPE` **`0.530 px` (`-%94.8`)** ve diverjans `MAE` **`%4.86`** seviyesine inerek `F02 <= 1.25 px` ve `F03 <= %5.0` eşiklerini eşzamanlı geçti.
  - **`B3` (İleri-Geri Örtüşme — `ABL-2 -> ABL-3`):** Genel diverjans `MAE` **`%4.39`** oldu; çift yönlü akış nedeniyle `1024px p95` süresi `0.783 sn` oldu ve `<= 1.80 sn` (`Q01`) bütçesi içinde kaldı.
  - **`B4` (4B RGB-D Derinlik — `ABL-3 -> ABL-4`):** 3B sarkma+12° eğilme hatası **`%121.58 -> %1.08`**'e düştü, kuraklık erken tespit kazancı `+28 sa (F1 = 0.591)`'den **`+56 sa (F1 = 0.951)`**'e çıktı. `ABL-4-DIS` eşlikçisi ise `EPE = 0.223 px`, `MAE = %3.57`, `p95 = 0.316 sn` sundu.

---

### 2.2 4 Uluslararası Veri Grubunda Sıfır-Ayar Çapraz Genelleme ve `ChronoRoot 2.0 NIR` Çözümü (`#17` — `22c36ee`)

- **Çözülen Sorun:** `ChronoRoot 2.0` (`2464x3280`) arkadan aydınlatmalı agar Petri plakalarında standart Otsu eşiklemesi parlak agar jelini (`%65.6`) yaprak sanıyordu.
- **Geliştirilen Çözüm (`src/m01/preprocessing.py` -> `segment_plant_roi(..., modality="NIR")`):** `fg_ratio > 0.45` polarite tespiti, `RETR_EXTERNAL` plaka konturu doldurma + dış kenar erozyonu ve yerel arka plan zarfı çıkarması (`local_bg - blur`, `p96` eşik) eklendi.

| Benchmark Veri Grubu | Modalite & Örnekleme | Ayrılmış `TEST` Kapsamı | Kinematik / Erken Tespit Çıktısı | Poligonal Green Uyumu (`>= %95`) | Çökme (`Q02`) |
|---|---|---|---|---|---|
| **1. Aberystwyth Leaf** | `RGB` (`Δt = 0.25 sa` + `24 sa` eş-faz) | `3` aktif `test` saksısı (`pot_09, 11, 12`) | `24 sa` eş-faz büyümesi: `+0.0033 .. +0.0058 sa^-1` | **`%97.94`** (`0.9647 – 0.9892`) | **`0`** |
| **2. KOMATSUNA RGB-D** | `4B RGB-D` (`Δt = 4.0 sa`) | `komatsuna_p01` (`51` geçerli adım) | 4B büyüme `+0.0143 sa^-1`; `F04 = +56 sa (F1 = 0.951)` | **`%99.35`** | **`0`** |
| **3. OPPD & Zenodo `10991581` Mısır** | `RGB` & `NGB` Yan-Görünüm (`Δt = 24.0 sa`) | `2` `OPPD test` + `p02_drought` vs `p03_control` | `OPPD` makro büyüme; gerçek mısırda **`+144.0 sa (+6 gün)`** erken tespit | **`%98.62`** *(OPPD)* | **`0`** |
| **4. ChronoRoot 2.0** | Tek-kanallı `NIR` (arkadan aydınlatmalı agar) | `3` `test` plakası (`rpi15_cam2`, `rpi7_cam1`, `rpi7_cam3`) | Aktif `2` fide plakası işlendi; `rpi7_cam3` düşük alanlı `2` adım `M01` fail-safe ile şeffaf atlandı | **`%99.10`** *(Aktif 2 plaka: `%99.31` ve `%98.90`)* | **`0`** |

*(Tüm `M01/M02/M03` parametreleri yalnızca `dev` kümesinde sabitlenmiş; 4 grubun ayrılmış `test` bölmelerine hiçbir eşik veya ağırlık değiştirilmeden uygulanmıştır.)*

---

### 2.3 `Tip-1..4` Yapılandırılmış Kök Neden Hata Analizi (`#17` — `22c36ee`)

`run_structured_error_taxonomy` fonksiyonu ile 4 hata sınıfının önlemsiz ve çözüm sonrası metrikleri hesaplandı ve `4×3` görsel tanı paneli (`outputs/week8_ablation_gui/week8_error_taxonomy_root_causes.png`) üretildi:

| Hata Sınıfı | Kök Neden | Önlemsiz Hata | Çözüm & Sonrası Hata | Değişim / Şeffaflık Notu |
|---|---|---|---|---|
| **Tip-1: Yaprak Örtüşmesi (*Self-Occlusion*)** | Üst yaprağın alt yaprak üzerine kaymasıyla sınırda sahte negatif diverjans | `MAE = %24.77` | `B3` ileri-geri tutarlılık maskesi -> **`MAE = %4.75`** | **`-%80.8`** (`+%104.5` süre, `p95 = 0.78 sn <= 1.80 sn`) |
| **Tip-2: Toprakta Yosun / Yeşil Arka Plan** | Nemli topraktaki yeşil alg/yosun veya yeşil su borusunun `ExG`'ye sızması | `mIoU = 0.8031` | `M01` bağlı bileşen + merkez Öklid kısıtı -> **`mIoU = 0.9606`** | `%100` yosun reddi (`komatsuna_p01` yeşil su borusu `mIoU = 0.9122` şeffaf raporlandı) |
| **Tip-3: Hızlı Sirkadiyen Sıçrama (`33.7 px`)** | Büyük (`> 15 px`) yer değiştirmenin doğrusal akış varsayımını bozması | `EPE = 7.1155 px` | Kaba-ince piramit + maske afin ön-hizalama -> **`EPE = 0.8263 px`** | **`-%88.4`** (`F02 <= 1.25 px` altında) |
| **Tip-4: Speküler Yaprak Parlaması (`>= 250`)** | 255 doygunluktaki LED yansımalarının uzamsal gradyanı sıfırlaması | `EPE = 0.9660 px` | `M01` Telea inpainting + `M02` `deglare` -> **`EPE = 0.6104 px`** | **`-%36.8`** |

---

### 2.4 `F05` Tkinter Masaüstü PC GUI, `CLI-GUI SHA-256` Eşliği ve `M04` Fail-Safe (`#18` — `b76f57d`)

- **Geliştirilen Kodlar:** Sinan Kabak'ın `src/m04/base.py` (`ExperimentReporterBase`) sözleşmesine dokunulmadan, ek GUI bağımlılığı gerektirmeyen Python yerleşik `tkinter` + `Pillow` arayüzü ve deterministik oturum köprüsü kuruldu:
  - `src/verification/week8_pc_gui_session.py` (`DesktopAnalysisSession`, `24` adımlı 4-panel önbellekli `get_frame_view`, `DeterministicMVPReporter` paylaşımlı `export_report`, `launch_tkinter_desktop_gui`)
  - `scripts/launch_week8_pc_gui.py` (`--headless-smoke` ve canlı masaüstü pencere modu)
  - `src/verification/__init__.py`, `tests/test_week8_ablation_and_gui.py` (`4/4 passed`), `docs/Hafta8_Ablasyon_Hata_Analizi_ve_Masaustu_Arayuz_Raporu.md`, `README.md`
- **Doğrulanan Nicel Kanıtlar (`komatsuna_p01`, `seed = 42`):**
  - **CLI vs GUI `%100` `SHA-256` Eşliği (`F05`):**
    - `CLI` & `GUI` JSON `SHA-256`: `ba326441f50f18f3bd85066d0928faae331458f7aca6b0ae734988e4d04a8d2b` (**`%100` Özdeş**)
    - `CLI` & `GUI` CSV `SHA-256`: `2ac344b5b1f9b7f28ea3866de56c2708d25cd038ab202e63cc18054988a5e773` (**`%100` Özdeş**)
  - **Önbellekli Kare Geçiş Süresi (`24` adımlı 4-panel):** Ortalama `0.0175 ms`, **`p95 = 0.0320 ms`**, maksimum `0.0801 ms` (`<= 200 ms` hedefi içinde). *(Dürüstlük notu: Bu ölçüm `get_frame_view` üzerinden önbellekten 4-panelli kareyi getirme süresidir; `Tkinter` penceresinin ekrana çizim süresi dahil değildir ve 9. haftada uçtan uca ayrıca ölçülecektir.)*
  - **`M04` Fail-Safe (`Q02`):** Geçersiz klasör (`ERR_INVALID_DIRECTORY`) ve `NaN/Inf` bozuk girdi (`ERR_CORRUPT_INPUT`) durumlarında uygulama çökmeden (`0` unhandled exception) `error_dump.json` kaydı yazıp `messagebox.showwarning` diyaloğu gösterdi.

---

### 2.5 Depo Bakımı, Windows UTF-8 / Yol Uyumluluğu ve Trello Düzenlemeleri (`#19` — `d6aa33e`)

- **Windows Uyumluluğu ve Doğrudan Çalıştırma (`ahmedtaha/hafta8-capraz-bakim` PR Dalı):**
  - Windows Türkçe karakterli çalışma dizininde ekip betiklerinin (`scripts/m02_*.py`, `scripts/m03_yumusatma_deneyi.py`, `src/m02/compare.py`, `src/m02/scenarios.py`) sorunsuz çalışması için `PROJECT_ROOT`, `stdout.reconfigure(encoding="utf-8")`, `m02.*` import ve `safe_imwrite` düzeltmeleri eklendi.
  - Tüm `tests/test_*.py` dosyalarının sonuna `if __name__ == "__main__":` doğrudan `pytest.main` çalıştırma bloğu eklendi.
  - `src/verification/mvp_pipeline.py` (`render_24h_isophase_circadian_curve_png`) ve `docs/Hafta5_Uctan_Uca_MVP_ve_Ara_Savunma_Raporu.md` içinde `24 sa` eş-faz grafiğine `>= 6.0 sa` gece/seyrek çekim boşluğu şeridi eklendi.
  - Ekip arkadaşlarının (`Ahmet Eren Aktaş` ve `Sinan Kabak`) dosyalarına doğrudan `main` üzerinde müdahale etmemek için bu değişiklikler ayrı `ahmedtaha/hafta8-capraz-bakim` dalında PR olarak hazırlandı.
- **Trello & Dokümantasyon:** `docs/Trello_Hafta7_Kartlari_AhmedTahaOzpinar.md` ve `docs/Trello_Hafta8_Kartlari_AhmedTahaOzpinar.md` oluşturuldu; 1–6. hafta Trello dokümanlarındaki commit kanıt linkleri ve 1. hafta AI anlatımı güncellendi.

---

## 3. Oluşturulan / Güncellenen Dosyalar ve Deney Çıktıları Envanteri

### Kod, Betik, Test, Bölme Manifestosu ve Dokümanlar
- **Çekirdek Modüller (`src/`):**
  - `src/m01/drought_pipeline.py`, `src/m01/__init__.py`
  - `src/m01/preprocessing.py`
  - `src/verification/week7_r06_and_maize_validation.py`
  - `src/verification/week8_ablation_and_error_analysis.py`
  - `src/verification/week8_pc_gui_session.py`
  - `src/verification/__init__.py`
  - `src/verification/mvp_pipeline.py`, `src/m02/compare.py`, `src/m02/scenarios.py` *(PR dalı `ahmedtaha/hafta8-capraz-bakim`)*
- **Çalıştırılabilir Betikler (`scripts/`):**
  - `scripts/prepare_datasets.py`
  - `scripts/evaluate_week7_r06_and_real_maize.py`
  - `scripts/evaluate_week8_ablation_and_errors.py`
  - `scripts/launch_week8_pc_gui.py`
  - `scripts/m02_*.py`, `scripts/m03_yumusatma_deneyi.py` *(PR dalı `ahmedtaha/hafta8-capraz-bakim`)*
- **Birim ve Entegrasyon Testleri (`tests/`):**
  - `tests/test_week7_r06_and_maize.py` (`4/4 passed`)
  - `tests/test_week8_ablation_and_gui.py` (`4/4 passed`)
  - Tüm `tests/test_*.py` dosyaları (`113/113 passed`)
- **Veri Bölmesi ve Raporlar (`data/splits/`, `docs/`, kök):**
  - `data/splits/maize_sideview_real_split.json`
  - `docs/Hafta7_R06_Kanopi_Doygunlugu_ve_Gercek_Misir_Dogrulamasi.md`
  - `docs/Hafta8_Ablasyon_Hata_Analizi_ve_Masaustu_Arayuz_Raporu.md`
  - `docs/Trello_Hafta7_Kartlari_AhmedTahaOzpinar.md`
  - `docs/Trello_Hafta8_Kartlari_AhmedTahaOzpinar.md`
  - `docs/Hafta7_8_Bireysel_Ilerleme_Raporu_AhmedTahaOzpinar.md` *(bu rapor)*
  - `README.md`

### Üretilen Görsel ve Sayısal Kanıt Çıktıları (`outputs/` — `.gitignore` Kapsamında, Trello Ekleri)
- **`outputs/week7_r06_maize/` (`4` dosya):**
  - `week7_r06_and_maize_report.json`
  - `week7_maize_timeseries.csv`
  - `week7_r06_overlap_and_real_ladder.png`
  - `week7_real_maize_droop_and_stress.png`
- **`outputs/week8_ablation_gui/` (`5` dosya + `2` eşlik dışa aktarım klasörü):**
  - `week8_ablation_and_cross_dataset_report.json`
  - `week8_ablation_table_metrics.csv`
  - `week8_ablation_study_chart.png`
  - `week8_error_taxonomy_root_causes.png`
  - `week8_pc_gui_dashboard_preview.png`
  - `cli_export/` ve `gui_export/` (`SHA-256` `%100` özdeş JSON & CSV çıktıları)

---

## 4. Mühendislik Şeffaflığı, AI Kullanım Yöntemi ve 9–10. Hafta Yol Haritası

### 4.1 Şeffaf Raporlanan Sınır Vakaları ve Olumsuz Bulgular
1. **Yoğun Örtüşmede `Farnebäck` (`+%38.66`) ve `R03 DIS` (`+%88.66`) Sızıntısı:** Zıt-yönlü kaymada güvenilir sanılan kenar piksellerine sızdıkları için `R06` altında iyileşmedikleri gizlenmeden raporlandı; yoğun örtüşmede `TV-L1 + R06` seçimi bilimsel olarak gerekçelendirildi.
2. **`ABL-1` Gama Kırılganlığı (`10.198 px` > `EXP-0 5.947 px`):** `B2` (Retinex/CLAHE) kapalıyken `TV-L1`'in parlaklık değişimine hassas kalması gizlenmedi ve `B2`'nin (`0.530 px`) kritik katkısı doğrudan kanıtlandı.
3. **`komatsuna_p01` (`TEST`) Yeşil Hidroponik Su Borusu (`mIoU = 0.9122`):** Test veri sızıntısı yapmamak için eşikler test kümesine göre değiştirilmedi.
4. **`komatsuna_p03` (`DEV`) Doygun Kontrol Sınırı:** `R06` plato algılama ile `F1` skoru `0.0625 -> 0.8158` (`+64.0 sa`) düzeyine yükseltilirken doygun kontrolde oluşan `5` yanlış alarm şeffafça not edildi.
5. **`maize_t01_p04` Sağ Kadraj Taşması & `ChronoRoot rpi7_cam3` Fail-Safe Atlaması:** Sınır vakaları ayrı etiketlenerek merkez/aktif test kümeleri temiz biçimde raporlandı.
6. **`Tkinter` Önbellek vs Ekran Çizim Süresi:** `p95 = 0.0320 ms` değerinin yalnızca önbellekten kare getirme süresi olduğu, Tk ekran çizim (render) süresini kapsamadığı açıkça belirtildi.

### 4.2 AI Kullanım Yöntemim (7. ve 8. Hafta Özeti)
Her iki haftada da Gemini'ye algoritmaların, deney düzeneklerinin ve arayüz mimarisinin **nasıl yapılacağını sordum**; sohbete attığı kodları doğrudan kopyala-yapıştır yapmak yerine satır satır okuyup mantığını anlayarak kendi kod tabanımıza bizzat kodladım. Gerçek veri üzerinde ortaya çıkan kritik uyarlamaları (`NDVI_NGB >= 0.22` ve `min_nir_intensity >= 42.0` sabit eşiği, üst `%12` LED raf kesimi, `±40` komşu durak `Q02` yedeği, `ChronoRoot` `fg_ratio > 0.45` agar polarite terslenmesi, erode toprak içi `B1` ölçümü, `CLI-GUI` ortak `DeterministicMVPReporter` katmanı ve olumsuz deney sonuçlarının şeffaf raporlanması) bizzat geliştirip tüm depoda `113/113` `pytest` koşusuyla doğruladım.

### 4.3 9–10. Haftaya Devreden Adımlar
- Sinan Kabak'ın `src/m04/` GUI geliştirmeleri ve Ahmet Eren Aktaş'ın son `src/m02/` güncellemeleriyle final entegrasyon duman testi.
- `Tkinter` masaüstü uygulamasında önbellek getirme süresine ek olarak uçtan uca ekrana çizim (`render`) süresinin ölçülmesi.
- Beklenmedik/bozuk girdi stres testi ve `12–18` sayfalık Birleştirilmiş Final Teknik Raporunun hazırlanması.
