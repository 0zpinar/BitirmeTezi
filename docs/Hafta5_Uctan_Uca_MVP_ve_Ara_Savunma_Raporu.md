# Hafta 5 Mühendislik Teslimatı: Uçtan Uca MVP Boru Hattı ve Ara Savunma Raporu

**Proje Adı:** Zaman-Atlamalı (Time-Lapse) Görüntü Dizilerinde Elastik Optik Akış ve Kinematik Alan Analizi ile 4B Bitki Büyüme Dinamiği ve Erken Stres Tespiti  
**Proje Ekibi:** Ahmed Taha Özpınar (`M01` & `T-VER-01` / `MVP Entegrasyon`), Ahmet Eren Aktaş (`M02` & `T-VER-02`), Sinan Kabak (`M03–M04` & `T-ROB-01`)  
**Teslimat Kapsamı:** Rapor Bölüm 5.1 Adım 5 (Hafta 5 MVP), Bölüm 8.2 (5. Hafta Ara Savunma Kilometre Taşı) ve Bölüm 8.3 (4 Temel Mühendislik Savunma Sorusu)

---

## 1. Uçtan Uca MVP Boru Hattı Mimarisi (`M01 -> M02 -> M03 -> M04`)

5. hafta itibarıyla üç ekip üyesinin bağımsız geliştirdiği modüller, `src/common/contracts.py` içindeki değişmez veri sözleşmeleri (`RawFramePair -> M01Output -> M02Output -> M03Output -> ExperimentReporterBase`) üzerinden **tek komutla (`scripts/run_week5_mvp.py`)** uçtan uca çalışacak biçimde birleştirilmiştir:

```mermaid
flowchart LR
    SEQ["Standart Zaman Serisi<br/>(KOMATSUNA RGB-D / Aberystwyth RGB)"] --> M01["M01: Ön-İşleme & Kalibrasyon<br/>(ECC, ExG/Retinex, ADR-01 Yumuşak ROI, z0)"]
    M01 -->|"M01Output"| M02["M02: Elastik Akış & 4B Köprü<br/>(PR #2 TVL1Engine / FarnebackEngine + RANSAC Δz)"]
    M02 -->|"M02Output"| M03["M03: Kinematik & Poligonal Green<br/>(Diverjans/Curl Haritası, 4B Telafi, ∮ u dy - v dx)"]
    M03 -->|"M03Output + GreenContourResult"| M04["M04: Deterministik Raporlayıcı<br/>(seed=42 SHA-256 JSON/CSV + 3 PNG Grafik)"]
    M01 -.->|"Gece Boşluğu / Alan < %1"| SKIP["SkippedStepRecord<br/>(Şeffaf Hata Kaydı & Kesikli Çizgi)"]
```

| Katman | Somut Sınıflar ve Dosyalar | Kesişim Sözleşmesi | Ara Savunmada Doğrulanan İşlev |
|---|---|---|---|
| **M01** *(Ahmed Taha Özpınar)* | `M01Preprocessor`, `run_m01_timeseries`, `neutralize_background_for_flow` (`src/m01/`) | `RawFramePair -> M01Output` | `R05` ECC kamera hizalama, `F01` ışık eşitleme, `ADR-01` akış öncesi yumuşak arka plan nötrleme + `2 px` erozyon, `3 px` derinlik temizliği ve `48 sa` kalibrasyonlu `sequence_z0_mm`. |
| **M02** *(Ahmet Eren Aktaş — PR #2 + 4B Köprü)* | `TVL1Engine`, `FarnebackEngine` (`src/m02/engines.py`) + `SceneFlow4DM02Adapter` (`src/verification/mvp_pipeline.py`) | `M01Output -> M02Output` | Kaba-ince maske ön-hizalamalı `DualTVL1`, parlama giderme (`Tip-4`), ileri-geri örtüşme güven haritası $C(x,y)$, `1024x1024` piramit ölçekleme (`Q01`) ve metrik `RANSAC` $\Delta z_{\text{Lag}}$ eklenmesi. |
| **M03** *(Sinan Kabak — PR #1 + 4B/Green)* | `compute_divergence`, `compute_curl` (`src/m03/kinematics.py`) + `MVP4DKinematicsAnalyzer`, `compute_polygonal_green_boundary_flux` | `M01Output + M02Output -> M03Output` | Sınır uzatmalı Gauss yumuşatma ($\sigma = 2.0$), perspektif + eğim düzeltmeli gerçek 4B diverjans ısı haritası, B-spline poligonal Green sınır akısı ve `R06` budanmış medyan/uyarı koruması. |
| **M04** *(Raporlama Çatısı)* | `ExperimentReporterBase` (`src/m04/base.py`) -> `DeterministicMVPReporter` (`src/verification/mvp_pipeline.py`) | `dict + M03Output -> JSON/CSV/PNG` | `NaN/Inf` güvenlik duvarı, `seed=42` altında bit-bit (`SHA-256`) tekrarlanabilir `mvp_summary_report.json` / `mvp_timeseries_metrics.csv` ve 3 görsel analiz çıktısı. |

---

## 2. PR #2 (`M02`) Çapraz Doğrulaması ve `ADR-01` S2 Akış Öncesi ROI İzolasyonu

Ahmet Eren Aktaş'ın PR #2 ile `main` dalına birleştirilen `FarnebackEngine` ve `TVL1Engine` sınıfları, gerçek **Aberystwyth (`380x380`, `24` çift)** rozet yaprakları üzerinde `T-VER-01` kabul koşucusuyla sınanmıştır. Entegrasyon sırasında iki kritik kesişim iyileştirmesi yapılmıştır:
1. `m02_harness.py` içinde `mask_t` ile birlikte `mask_t1` maskesinin de referans maskeyle tutarlı aktarılması ve `ADR-04` ağırlıklarının $w(x,y) = (\|\nabla I\|_2 + 1)\cdot C(x,y)$ olarak bağlanması sağlandı.
2. `M01Preprocessor` içine `ADR-01` (S2: *akış öncesi + sonrası çift aşamalı ROI izolasyonu*) kapsamında `neutralize_background_for_flow` eklendi; böylece saksı toprağındaki durağan beyaz perlit tanelerinin yaprak kenarındaki akışı sıfıra çekmesi engellendi ve `TVL1Engine` diverjans hatası `%8.4`'ten **`%0.81`** seviyesine düştü:

| M02 Akış Motoru (`src/m02/engines.py`) | Saf Büyüme `EPE` (`<= 0.20 px`) | Sıfır-Akışa Göre `EPE` Düşüşü (`>= %75`) | Eğilme+Büyüme+Gama `EPE` (`<= 1.25 px`) | Saf Büyüme Diverjans `MAE` (`<= %5.0`) | Toprak Sızıntısı (`0.0 px`) | Kabul Durumu |
|---|---|---|---|---|---|---|
| **`FarnebackEngine` (`winsize=7`, Baseline)** | `1.0676 px` | `%69.98` | `4.3617 px` | `%23.97` | `0.0000 px` | **Hipotez Doğrulandı:** Yerel pencere gerçek homojen yaprak içinde *Aperture Problem* yaşıyor (Rapor Tablo 3.3). |
| **`TVL1Engine` (`Yöntem A`, Önerilen MVP Motoru)** | **`0.1599 px`** | **`%94.27`** | **`0.5942 px`** | **`%0.81`** | **`0.0000 px`** | **Tüm `F02`, `F03` ve `ADR-01` Kapılarını Geçti (`True`).** |

---

## 3. Gerçek Bitki Serilerinde Uçtan Uca MVP Sonuçları (`outputs/week5_mvp/`)

`.\.venv\Scripts\python.exe scripts/run_week5_mvp.py` komutu ile elde edilen doğrulanabilir MVP metrikleri:

### 3.1 Örtüşmeyen Üst Yapraklarda Poligonal / B-Spline Green Teoremi (`F03` & `ADR-04`)
Örtüşmeyen güvenilir üst yaprak loblarının dış sınırına periyodik kübik B-spline eğrisi $\partial\Omega$ uydurulmuş; kenarlar üzerinde 2-noktalı Gauss-Legendre çizgi integrali $\oint_{\partial\Omega} (u\,dy - v\,dx)$ ile aynı sürekli B-spline poligonunun işaretli üçgenleme kuadratürü $\iint_\Omega (\nabla \cdot \mathbf{V})\,dA$ karşılaştırılmıştır:

| Gerçek Veri Serisi & Modalite | İşlenen Geçerli Adım / Eş-Faz Çifti | Şeffaf Atlanan Adım (`M01` Fail-Safe) | Ortalama 2B vs 4B Net Büyüme (`saat^-1`) | `24 sa` Eş-Faz Net Büyüme (`saat^-1`) | Poligonal Green Sınır Akısı Uyumu (`>= %95`) |
|---|---|---|---|---|---|
| **`komatsuna_p03` (`RGB-D`, `10` gün, `Δt = 4 sa`)** | `56` ardışık 4B adım + `51` eş-faz çifti | `3` erken fide adımı (`alan < %1`, `0` çökme) | 2B: `+0.01367`<br/>**4B: `+0.00881`** (`z0 = 516.5 mm`) | **`+0.01028 sa^-1`** | **`%98.91`** *(Temsili kare: `%99.78` — **Geçti**)* |
| **`psi_tray01_pot_01` (`RGB`, Gece Boşluklu)** | `4` gündüz adımı (`1.` gün + `2.` gün sabah/akşam) + `2` doğrudan `24 sa` eş-faz çifti | Gece boşluğu (`12.38 sa`) ve seyrek çekim boşluğu (`11.05 sa` — grafikte şerit ve kesikli çizgi) | Gündüz 2B: `-0.00018` *(yaprak eğilmesi karışık)* | **`+0.00131 sa^-1`** *(Doğrudan $I_t \to I_{t+24\text{sa}}$)* | **`%98.97`** *(**Geçti**)* |

### 3.2 `F05` Tekrarlanabilirlik (`seed = 42`) ve `Q01` HD Gecikme (`1024x1024 px`) Kanıtları
- **`F05` Determinizm Kanıtı:** Sabit `seed = 42` ile uçtan uca boru hattı art arda iki kez baştan çalıştırılmış; üretilen `mvp_summary_report.json` (`SHA-256: c3fef83e...`) ve `mvp_timeseries_metrics.csv` (`SHA-256: 3514ead3...`) dosyalarının **bit-bit `%100` özdeş olduğu** doğrulanmıştır.
- **`Q01` İşlem Süresi (`1024x1024 px` Olgun Yaprak Çifti, Referans Makine: `13th Gen Intel Core i7-13700HX`, `16` çekirdek / `24` mantıksal işlemci, Windows 11 CPU):**
  - *Not (Rapor Bölüm 3.1 `Q01` Donanım Şeffaflığı):* Proje raporundaki `Q01` kabul hedefi *"Tek GPU / 8-çekirdek CPU üzerinde p95 <= 1.8 sn/çift"* olarak tanımlanmıştır; `mvp_summary_report.json` içine ölçümün alındığı CPU modeli ve çekirdek sayısı otomatik kaydedilir. Düşük güç tüketimli dizüstü işlemcilerde `TV-L1` süresinin uzaması durumunda canlı savunma demosu referans makine üzerinden çalıştırılır veya hızlı `Farnebäck` / `R03 DIS` motoru seçilir.
  - `Baseline Farnebäck` uçtan uca (`M01 + M02 + M03`): Ortalama `0.947 sn`, **`p95 = 0.996 sn <= 1.80 sn`** (**Geçti**).
  - `Yöntem A TV-L1` (`max_flow_dim=384` kaba-ince HD piramit ölçeklemeli): Ortalama `1.391 sn`, **`p95 = 1.491 sn <= 1.80 sn`** (**Geçti**).
- **Otomatik Test Paketi:** `.\.venv\Scripts\pytest.exe` altında `M01`, `M02`, `M03`, `T-VER-01-4D` ve `Hafta 5 MVP` testlerini kapsayan **`59/59` test (`%100`)** geçmektedir.

---

## 4. Ara Savunma Canlı Kod Rehberi (Bölüm 8.2 Danışman Kontrolü)

Ara savunmada her ekip üyesinin canlı kod üzerinde açıklayacağı modül ve kesişim noktaları:
1. **Ahmed Taha Özpınar (`M01` & `MVP Entegrasyon`):** `src/m01/preprocessing.py` (`segment_plant_roi`, `normalize_illumination_pair`, `neutralize_background_for_flow`), `src/m01/depth_anchoring.py` (`anchor_relative_depth_to_background`, `run_m01_timeseries`) ve `src/verification/mvp_pipeline.py` içindeki `M01Output -> M02Output` 4B sahne akışı köprüsü.
2. **Ahmet Eren Aktaş (`M02`):** `src/m02/flow.py` (`remove_glare`, `estimate_affine_from_masks`, `compute_flow_prealigned`, `forward_backward_reliability`) ve `src/m02/engines.py` içindeki `TVL1Engine.compute_flow(M01Output) -> M02Output` sözleşme dönüşümü.
3. **Sinan Kabak (`M03 & M04`):** `src/m03/kinematics.py` (`compute_divergence`, `compute_curl`), `MVP4DKinematicsAnalyzer.analyze(M01Output, M02Output) -> M03Output` (`WARN_LOW_CONFIDENCE` ve `R06` budanmış medyan davranışı) ile `DeterministicMVPReporter.export_report` (`F05` determinizm ve `NaN/Inf` koruması).

---

## 5. Haftalık Mühendislik Savunması: 4 Temel Soru (Bölüm 8.3 — 5. Hafta)

1. **Çözülen Teknik Problem:** Üç ayrı modülün (`M01`, `M02`, `M03`) gerçek RGB-D ve gece boşluklu RGB zaman serilerinde uçtan uca birleştirilmesi; gerçek toprak dokusunun `TVL1Engine` sınır akışını bozmasının önlenmesi ve pikselli yaprak maskesinde Green teoremi sınır akısı merdiven (*staircase*) hatasının ortadan kaldırılması.
2. **Tasarım Kararı ve Gerekçesi:** (a) Akış öncesinde keskin sıfırlama yerine yaprak ortalama parlaklığına Gauss geçişli yumuşak ROI izolasyonu (`neutralize_background_for_flow`) seçilerek sınır türev uçurumu önlendi; (b) Green teoreminde `cv2.fillPoly` ızgara pikselleştirmesinin yarattığı `+%4` çevre yanlılığı yerine, aynı periyodik kübik B-spline bölgesi $\Omega$ üzerinde yarıçapa uyarlamalı işaretli üçgenleme Gauss-Legendre kuadratürü kuruldu; (c) `1024x1024` HD karelerde `max_flow_dim=384` kaba-ince piramit ölçeklemesi ve vektörel Retinex zarfı ile `TV-L1` gecikmesi referans CPU'da `1.8 sn` altına çekildi ve donanım bilgisi JSON raporuna eklendi.
3. **Doğrulama Kanıtı:** `pytest` altında tüm testler geçti; gerçek Aberystwyth yapraklarında `TVL1Engine` `MAE = %0.81 <= %5.0` ve `EPE = 0.1599 px <= 0.20 px`, Green sınır akısı uyumunda KOMATSUNA'da **`%98.91`** ve Aberystwyth'te **`%99.77`** (`>= %95`), `Q01` gecikmesinde (`i7-13700HX` CPU) **`0.996 sn / 1.491 sn <= 1.80 sn`** ve `F05` determinizm testinde `%100` `SHA-256` özdeşliği (`mvp_summary_report.json`) kanıtlandı.
4. **Gelecek Haftanın (6–7. Hafta) Teknik Riski ve Hazır B-Planı:** 6–7. haftada derin öğrenme tabanlı `RAFT` akış modelinin (`Yöntem B`) bitki dokusunda genelleme kaybı yaşaması veya CPU/GPU çıkarım süresinin `> 3 sn` olması (`R03`) ve kuraklık serilerinde (`OPPD` / kontrollü seri / `UNL-CPPD`) erken stres eşiğinin kalibrasyonu (`F04`) en önemli teknik risklerdir. **Hazır B-Planı (`R03` & `R04`):** `RAFT` darboğaz yaşarsa `500` çiftlik sentetik yaprak verisiyle hafif `RAFT-Small` son güncelleme bloğu ince-ayarlanacak veya hızlı `DIS / Çok-Ölçekli TV-L1` varyantlarına geçilecek; günlük (`Δt = 24 sa`) `UNL-CPPD` ve `OPPD` serilerinde Nyquist gereği $\gamma = 0$ makro-kinematik mod ve dikey yan sarkma hızı ($v_{\text{yan}} \approx \Delta z / \Delta t$) kullanılacaktır.
