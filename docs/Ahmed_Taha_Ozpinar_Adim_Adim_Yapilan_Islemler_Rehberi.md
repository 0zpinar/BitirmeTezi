# Ahmed Taha Özpınar — Projede Yaptığım Tüm İşlemlerin Adım Adım Teknik Rehberi

> **Amaç:** Bu belge, danışman *"Projede tam olarak hangi adımları sen yaptın, bir görüntü içeri girdiğinde senin kodun sırayla hangi işlemlerden geçiriyor, hangi kararları neden verdin?"* diye sorduğunda her adımı dosya adı, mantığı ve kanıtlı sayısıyla net biçimde anlatabilmen için hazırlanmıştır.

---

## 0. Hoca Nasıl Sorar? — Kaba Adım Adı ↔ Bizim Projedeki Karşılığı (Ezber Kalkanı)

Hoca savunmada bizim kod isimlerimizi (`ADR-01`, `R05`, `ROI`) değil, **klasik görüntü işleme / yazılım mühendisliği kavramlarını** sorar. Aşağıdaki tablo *"Hoca bunu sorarsa aslında benim hangi adımımı soruyor?"* sorusunun birebir cevabıdır:

| Hocanın Sorabileceği Kaba / Klasik Terim | Hangi Ana Adımın Altında? | Bizim Projedeki Adı ve Senin Vereceğin 1 Cümlelik Cevap |
|---|---|---|
| **Veri Hazırlama / Veri Temizleme / Standartlaştırma** | **Adım 1** (Veri Hattı) | 4 farklı veri setini tek klasör/zaman şemasına (`rgb`, `depth`, `mask`, `timestamps.csv`) çevirdim ve yetim `mask_0006.png` hatasını temizledim. |
| **Train–Val–Test Ayrımı / Veri Sızıntısı (Data Leakage) Önleme** | **Adım 1.2** (Veri Bölme) | **`Plant-ID Disjoint Split`** (`%60 dev / %20 val / %20 test`): aynı fiziksel bitkinin hiçbir karesinin hem ayar hem test kümesine düşmemesini garanti ettim. |
| **Girdi Doğrulama / Hata Yönetimi / Dayanıklılık (Exception Handling & Fail-Safe)** | **Adım 2.1 – 2.2** (`M01` Kalite Kapısı) | Bozuk (`0` bayt) PNG, `NaN/Inf`, boyut uyuşmazlığı, gece karanlığı (`< 15`) ve LED patlamasında (`≥ 248`) program çökmez; o çifti yalıtıp kodla (`ERR_*`) atlar. |
| **Görüntü Onarma / Parlama Silme (*Inpainting*)** | **Adım 2.3** (`M01` Ön-İşleme) | **`Tip-4` Speküler Parlama Yamama:** Islak yapraktaki beyaz LED yansımalarını (`≥ 250`) **Telea Inpainting** ile komşu yaprak dokusundan onardım (`EPE -%36.8`). |
| **Maskeleme / Ön Plan–Arka Plan Ayırma / Bölütleme (*Segmentation*) / Eşikleme (*Otsu Thresholding*)** | **Adım 2.4** (`M01` ROI Segmentasyonu) | **Yaprak Maskeleme (`ROI`):** Topraktan yaprağı ayırdım — `RGB`'de `ExG + CIE L*a*b* + Otsu`, `NGB` mısırda `NDVI_NGB`, `NIR` agar plakasında ters polarite maskelemesi yaptım (`test mIoU = 0.9306`). |
| **Bağlı Bileşen Analizi (*Connected Components*) / Nesne Filtreleme** | **Adım 2.4** (`M01` Yosun Eleme) | **`Tip-2` Yosun Reddi:** Saksı kenarındaki yeşil yosun lekelerini ana bitki rozetinden ayırmak için bağlı bileşen + merkeze uzaklık filtresi uyguladım (`%100` yosun reddi). |
| **Odak Bulanıklığı Tespiti (*Blur Detection* / Laplacian)** | **Adım 2.4** (`M01` Kalite Tanısı) | Kamera odağı kaydığında `Laplacian varyansı < 12.0` ile bulanıklığı otomatik yakalayıp tanı bayrağı (`blur_warning`) ürettim. |
| **Görüntü Hizalama / Kayıt / Kamera Stabilizasyonu (*Image Registration*)** | **Adım 2.5** (`M01` `R05` Titreme Telafisi) | Yaprağı maskeyle dışlayıp yalnızca sabit saksı/toprak üzerinden **`ECC` (`ORB + RANSAC` yedekli)** ile iki kareyi hizaladım; kamera titremesini `-%93.41` düşürdüm. |
| **Renk Uzayı Dönüşümü / Işık Dengeleme / Histogram Eşitleme (*CLAHE*, *Retinex*, *Gama*)** | **Adım 2.6** (`M01` Aydınlatma Normalizasyonu) | `RGB → CIE L*a*b*` dönüşümü, arka plana çıpalı **gama/kazanç eşitleme**, **Retinex** ve yerel histogram eşitleme (**`CLAHE`**) yaptım (`γ = 1.38` altında sapma `%0.178`). |
| **Performans Optimizasyonu / Arama Tablosu (*LUT*) / Görüntü Piramidi** | **Adım 2.6** (`Q01` HD Hızlandırma) | `1024×1024` yüksek çözünürlüklü karelerde **`256`-girişli LUT** ve **`0.5×` piramit alt-örnekleme** ile işlem süresini `1.20–1.25 sn` (`≤ 1.80 sn`) altına indirdim. |
| **Morfolojik İşlemler (*Erosion* / Aşındırma, *Dilation* / Genişletme, Açma–Kapama)** | **Adım 2.4, 2.5, 2.7** (`ADR-01` & Maske Temizliği) | (1) Maske temizliğinde açma/kapama, (2) hizalamada yaprağı dışlamak için genişletme (*dilation*), (3) **`ADR-01`**'de yaprak-toprak sınır hatasını kesmek için **`2 px` aşındırma (*erosion*)** (`-%64.77` sınır hatası) + `5 px` Gauss geçişli yumuşak toprak nötrleme kullandım. |
| **3B Derinlik İşleme (*RGB-D*) / Düzlem Uydurma (*RANSAC*) / Kalibrasyon (En Küçük Kareler)** | **Adım 2.8 & 3.2** (`ADR-03` & 4B Sahne Akışı) | `Z ≤ 0` deliklerini ve kenardaki uçuşan pikselleri (*flying pixels*) temizledim, **`RANSAC`** ile 3B yaprak eğimi (`cos θ`) uydurdum ve arka plan derinliğini En Küçük Kareler ile kalibre ettim (`RMSE: 243.2 → 1.68 mm`). |
| **Zaman Serisi Örnekleme / Adaptif Adım (*Frame Stride*) / Eş-Faz (*Isophase*)** | **Adım 2.8** (`ADR-02` & `24 sa` Eş-Faz) | `15 dk` gürültüsünde hareketi `1–4 px` bandına taşıyan adaptif kare atlama (`SNR: 1.98x → 13.72x`) ve gece boşluklarını aşan `24 sa` eş-faz (`I_t → I_{t+24sa}`) penceresi kurdum. |
| **Sentetik Veri Üretimi / Simülasyon / Yer Gerçeği (*Ground Truth*)** | **Adım 3** (`T-VER-01` & `T-VER-01-4D`) | Gerçek bitkide piksel hızı bilinmediği için cevabı matematiksel olarak kesin (`∇ · V = 2α`) olan `500` çiftlik sentetik büyüme ve 3B sarkma simülatörü yazdım. |
| **Optik Akış (*Optical Flow*) / Hareket Tahmini** | **Adım 3 & 4** (`M02` Doğrulama & `R03 DIS`) | Ana `M02` motorlarını (`TV-L1`, `Farnebäck`) Ahmet Eren yazdı; ben `M02`'yi sınayan simülatörü, yumuşak toprak nötrlemeyi ve GPU'suz hızlı **`R03 DIS`** yedek motor entegrasyonunu yaptım. |
| **Büyüme Hesabı / Sayısal İntegral (*Green Teoremi*) / Anomali ve Erken Uyarı (Z-Skoru)** | **Adım 4** (`F03`, `F04`, `R06`) | Ana `M03` türevini Sinan yazdı; ben 4B düzeltmeyi, **B-Spline Green sınır integralini** (`%97.9–99.4`), yoğun örtüşmede **`IQR` budanmış medyanı (`R06`)** ve **Z-skoru tabanlı erken stres alarmını (`Φ_stres`)** uçtan uca birleştirdim. |
| **Ablasyon Çalışması (*Ablation Study*) & Kök Neden Hata Analizi** | **Adım 4** (Tablo 6.2 & `Tip-1..4`) | 4 bileşeni (`B1` Maskeleme, `B2` Işık, `B3` Örtüşme, `B4` 4B Derinlik) **tek tek kapatıp açarak** her birinin katkısını sayılarla kanıtladım. |
| **Çoklu İş Parçacığı (*Multithreading*) / Önbellekleme (*Caching*) / Arayüz Geliştirme (GUI)** | **Adım 5** (`PC GUI v2` & `F05`) | Arayüz donmasın diye analizi arka plan `Thread + Queue`'da çalıştırdım, kareleri RAM'de önbellekledim (`9–20 ms ≤ 200 ms`) ve gerçek yaprak fotoğraflı minimalist `Tkinter` GUI kurdum. |
| **Birim Testi / Stres Testi / Kabul Testi / Tekrarlanabilirlik (*Determinizm & SHA-256*)** | **Adım 5** (`S1–S8` & `F01–Q02`) | `8` senaryolu bozuk girdi stres bataryası (`0` çökme), `7/7` eşzamanlı kabul matrisi ve **`SHA-256` hash kontrolü** ile CLI ve GUI'nin bit-bit özdeş olduğunu kanıtladım. |
| **Dağılım-Dışı (*Out-of-Distribution*) / Sıfır-Ayar (*Zero-Shot*) Dış Veri Testi** | **Adım 6** (Harici Kinoa & *Fittonia*) | Hiç parametre değiştirmeden 2-fazlı Kinoa (`Büyüme → Kuruma`) ve *Fittonia* (`Sulama Canlanması`) dış verilerinde sistemi sınadım; ayrıca herhangi bir fotoğraf klasörü/videoyu içeri alan CLI aracı yazdım. |

---

## Genel Bakış: Senin Sorumlu Olduğun 6 Ana Katman

1. **Veri Hattı, Standart Şema ve Sızıntısız Bölme (`src/m01/schema.py`, `splitter.py`, `tray_cropper.py`)**
2. **`M01` Ön-İşleme, Çoklu-Modalite ROI, Kamera Hizalama ve 4B Derinlik Hazırlığı (`src/m01/preprocessing.py`, `depth_anchoring.py`, `drought_pipeline.py`)**
3. **Ahmet Eren'in `M02` Modülü İçin Çapraz Doğrulama & 4B Sahne Akışı (`T-VER-01` / `T-VER-01-4D`: `src/verification/synthetic_simulator.py`, `m02_harness.py`, `scene_flow_4d.py`)**
4. **Uçtan Uca Sistem Entegrasyonu (`M01→M04`), `R03/R06` Risk Planları, Tablo 6.2 Ablasyon ve `Tip-1..4` Hata Analizi (`src/verification/mvp_pipeline.py`, `week6..8_*.py`)**
5. **Minimalist Masaüstü Uygulaması (`PC GUI v2`), `S1–S8` Stres Bataryası ve `F01–Q02` Kabul Kapısı (`src/verification/week8_pc_gui_session.py`, `week9_pc_gui_and_acceptance.py`)**
6. **2-Fazlı Harici Açık Veri Doğrulaması (`NPEC Kinoa` & `Fittonia`), Fotoğraf/Video İçe Aktarıcı ve Final PDF Derleyici (`src/verification/external_validation.py`, `scripts/import_external_plant_data.py`, `scripts/build_final_report_pdf.py`)**

---

## Adım 1 `[Veri Hazırlama, Temizleme & Veri Sızıntısı Önleme]`: Ham Veri Setlerini Tek Standart Şemaya Çevirme ve Bölme

### 1.1 Dört Farklı Uluslararası Veri Setini Standartlaştırma
- **Ne yaptın:** Birbirinden tamamen farklı klasör, çözünürlük ve kamera formatlarına sahip 4 açık veri setini (`Aberystwyth Leaf RGB`, `KOMATSUNA 4B RGB-D`, `OPPD & Zenodo 10991581 NGB Mısır`, `ChronoRoot 2.0 NIR`) tek bir ortak şemaya indirdin:
  - Her bitki kendi klasöründe: `rgb_0000.png`, varsa `depth_0000.png` (`16-bit mm`), varsa `mask_0000.png` ve zaman tablosu `timestamps.csv`.
- **Özel mühendislik çözümlerin:**
  - `Aberystwyth` tepsisinde (`2560×1920`) `20` ayrı saksıyı kırpıp (`380×380` ROI) boş saksıları ayıkladın (`src/m01/tray_cropper.py`).
  - `UNL-CPPD` portalı `HTTP 404` verince durmadan alternatif açık veri olan `Zenodo 10991581` NC State mısır arşivini `HTTP-Range` ile tüm dev arşivi indirmeden bellek içi seçerek çektin.
  - **Hafta 9 Yetim Maske (`mask_0006.png`) Keşfi:** `Aberystwyth test mIoU`'nun bir koşuda `0.8971`'e düşmesini inceleyip, `write_standard_plant_sequence` fonksiyonunun eski 7-karelik koşudan kalan akşam `mask_0006.png` dosyasını silmeden yeni 9-karelik sabah `rgb_0006.png` üzerine yazdığını buldun. Yazım öncesi otomatik klasör temizliği ve regresyon testi ekledikten sonra `Aberystwyth test mIoU` **`0.9364`** değerine döndü.

### 1.2 Sızıntısız Bölme (`Plant-ID Disjoint Split`)
- **Dosya:** `src/m01/splitter.py` (`data/splits/*.json`).
- **Ne yaptın:** Aynı fiziksel bitkinin farklı saatlerdeki veya farklı açılardaki (`0°`/`90°`) fotoğrafları kesinlikle aynı bölmede (`%60 dev / %20 val / %20 test`) tutuldu ve `verify_no_leakage` ile otomatik doğrulandı.
- **Neden kritik:** Tüm eşik ve parametreler yalnızca `dev` kümesinde sabitlendi; `test` kümesine bakıp kural uydurulmadı (*test leakage* sıfırlandı).

---

## Adım 2 `[Ön-İşleme: Kalite Kapısı, Parlama Onarma, Maskeleme, Hizalama, Işık Eşitleme, Morfoloji & 3B Derinlik]`: Bir Görüntü Çifti `M01`'e Girdiğinde Sırayla Hangi 8 İşlemden Geçer?

Hocanın en sevdiği soru: *"İki fotoğraf (`I_t`, `I_{t+1}`) senin `M01Preprocessor.process()` fonksiyonuna girdiğinde satır satır ne oluyor?"* (`src/m01/preprocessing.py` ve `src/m01/depth_anchoring.py`):

1. **Şekil, Çözünürlük ve `NaN / Inf` Güvenlik Kapısı (`Q02`):**
   - İki karenin boyutları uyuşmuyorsa `ERR_RESOLUTION_MISMATCH`, `NaN / Inf` veya `0`-bayt bozuk dosya varsa `ERR_CORRUPT_INPUT` fırlatılır.
   - `run_m01_timeseries(..., isolate_corrupt_frames=True)` sayesinde dizi ortasındaki tek bir bozuk dosya tüm analizi çökertmez; yalnızca o çift yalıtılıp `skipped_steps` listesine yazılır.
2. **Zaman Aralığı, Gece Karanlığı ve LED Aşırı Pozlama Filtresi:**
   - `dt ≤ 0` veya `dt > 2× periyot` ise, gece karesi çok karanlıksa (`ortalama parlaklık < 15.0`) veya LED parlaması kareyi patlattıysa (`≥ 248.0` veya piksellerin `≥ %85`'i doygun) çift `ERR_INVALID_FRAME` koduyla elenir.
3. **Speküler Yaprak Parlamasını Yamama (`Tip-4`):**
   - Islak yapraktaki `R, G, B ≥ 250` beyaz ışık yansımaları optik akış gradyanını sıfırladığı için `_inpaint_specular_highlights` (Telea *inpainting*) ile komşu yaprak dokusundan doldurulur.
   - **Kanıt:** Parlama bölgesi akış hatası `0.9660 px → 0.6104 px` (**`-%36.8`**).
4. **4 Farklı Kamera Modalitesine Göre Yaprak Segmentasyonu (`ROI`, `F01`):**
   - **`RGB` (`Aberystwyth`, `KOMATSUNA`, `OPPD`, `NPEC Kinoa`, `Fittonia`):** `%70 ExG + %30 CIE L*a*b*` yeşillik skoru + Otsu eşiği + fiziksel klorofil bekçisi (`G > 1.04R, 1.08B`) + bağlı bileşen / rozet merkezi Öklid uzaklık filtresi ile nemli topraktaki yeşil yosunlar **`%100`** reddedilir (`Tip-2`, `mIoU: 0.8031 → 0.9606`).
   - **`NGB` (NC State Mısır, `R = NIR`):** Üstteki `%12` LED rafı kesilir; kırmızı kanal yakın kızılötesi olduğu için `ExG` yerine `NDVI_NGB = (NIR − B) / (NIR + B) ≥ 0.22` kullanılır.
   - **`NIR` (`ChronoRoot 2.0` Petri Plakaları):** Arkadan aydınlatmalı parlak agar jelinin yaprak sanılmasını önlemek için `fg_ratio > 0.45` ters polarite tespiti + yerel arka plan zarfı (`local_bg − blur`) uygulanır.
   - **Kalite Kontrolleri:** Yaprak alanı `< %1` ise boş saksı/bebek fide (`ERR_INVALID_FRAME`) olarak atlanır; `Laplacian varyansı < 12.0` ise odak bulanıklığı tanı bayrağı (`blur_warning = 1.0`) yakılır.
   - **Kanıt:** Ayrılmış `test` kümelerinde birleşik **`mIoU = 0.9306 ≥ 0.92`** (`Aberystwyth test: 0.9364`, `KOMATSUNA test: 0.9133`).
5. **Mikro-Kamera Titremesi Telafisi (`R05`):**
   - Yaprak maskesi genişletilerek dışlanır; yalnızca hareketsiz saksı/toprak pikselleri üzerinde `ECC` (`ORB + RANSAC` yedekli; mısırda üst LED rafı faz korelasyonu) ile ikinci kare birinciye hizalanır.
   - **Kanıt:** `1.9503 px` yapay kamera titremesi **`0.1285 px`**'e indirildi (**`-%93.41`**).
6. **Arka Plana Çıpalı Işık Normalizasyonu (`F01`) & HD Hızlandırma (`Q01`):**
   - Hareketsiz topraktaki parlaklık değişiminden gama/kazanç katsayısı hesaplanır; `LAB` uzayında sınır-korumalı Retinex + `CLAHE` uygulanır (`γ = 1.38` ışık kaymasında sapma **`%0.178 ≤ %5.0`**).
   - `1024×1024` (`≥ 768 px`) HD karelerde yalnızca yüksek çözünürlük dalına izole edilen `256`-girişli `LUT` + `0.5×` piramit hızlandırmasıyla `< 768 px` çıktıların `SHA-256` özetleri bit-bit korunurken işlem süresi **`1.20–1.25 sn ≤ 1.80 sn`** (`Q01`) altına indirildi.
7. **Çift Aşamalı Toprak İzolasyonu ve `2 px` Sınır Erozyonu (`ADR-01`):**
   - Akış hesaplanmadan önce toprağın dokusu `5 px` Gauss geçişli yumuşak maskeyle nötrlenir (`neutralize_background_for_flow`); böylece `TV-L1` kenarda sıfır toprak hareketine takılmaz (`TV-L1` Aberystwyth `MAE: %8.4 → %0.81`).
   - Akış sonrası türev alınacak maske `2 px` içeri daraltılır (`eroded_mask_t`), sınır diverjans hatası **`-%64.77`** düşer (`≥ %40` hedefi geçti).
8. **4B Derinlik Temizliği, Arka Plan Çıpalama ve Adaptif Zaman Adımı (`ADR-02`, `ADR-03`):**
   - `RGB-D` derinlik haritasındaki `Z ≤ 0` delikleri ve `3 px` sınır uçuşan pikselleri (*flying pixels*) elenir; kaymalı derinlikte durağan arka plan En Küçük Kareler çıpalaması uygulanır (`RMSE: 243.23 → 1.68 mm`).
   - `15 dk` aralıklı `Aberystwyth`'te hareket `< 0.2 px` gürültüde ezildiği için `select_adaptive_stride_k` hareketi `1–4 px` bandına taşır (`k=1` `SNR = 1.98x` → `k=8` **`13.72x`**); gece boşlukları `24 sa` eş-faz (`I_t → I_{t+24sa}`) çiftiyle aşılır.
   - Çıktı: sonraki `M02` modülüne verilen tertemiz **`M01Output`** sözleşmesi.

---

## Adım 3 `[Sentetik Simülasyon, Yer Gerçeği Üretimi & 4B Geometri]`: `M02` İçin Çapraz Doğrulama (`T-VER-01`) ve 4B Sahne Akışı (`T-VER-01-4D`)

- **Dosyalar:** `src/verification/synthetic_simulator.py`, `src/verification/m02_harness.py`, `src/verification/scene_flow_4d.py`, `tests/test_t_ver_01_simulator.py`.
- **Ne yaptın:**
  1. **Merkez-Odaklı Sentetik Büyüme Simülatörü (`T-VER-01`):** Görüntüyü sol-üst köşeden değil yaprak kütle merkezi `x_c` etrafında `x' = x_c + (1 + α)(x − x_c)` büyütüp küresel kaymayı sıfırladın; böylece teorik yer gerçeği kesin olarak `∇ · V = 2α` olan `500` çiftlik doğrulama seti kurdun (`WLS` öz-doğrulama hatası `%0.425` sentetik / `%0.817` gerçek `KOMATSUNA`).
  2. **4B Perspektif ve Eğim Düzeltmesi (`T-VER-01-4D`):** Akışla takip edilen materyal noktanın Lagrangian derinlik değişimi (`Δz_Lag`) ve RANSAC yaprak düzlemi eğimi (`cos θ`) ile `(∇ · V)_gerçek = ∂u/∂x + ∂v/∂y + 2·Δz_Lag/(z_0·Δt) − Δ(ln cos θ)/Δt` denklemini uyguladın.
  - **Kanıt:** `10 mm` aşağı sarkma + `12°` eğilme senaryosunda ham 2B kameranın yaptığı **`%121.68`** sahte küçülme hatası 4B düzeltmeyle **`%1.08–%1.89`** seviyesine indi (`F03 ≤ %5.0`).

---

## Adım 4 `[Sistem Entegrasyonu, Sayısal İntegral, Anomali Tespiti & Ablasyon Deneyi]`: Uçtan Uca Entegrasyon (`M01→M04`), Risk Planları (`R03`, `R06`), Tablo 6.2 Ablasyon ve `Tip-1..4`

- **Dosyalar:** `src/verification/mvp_pipeline.py`, `week6_raft_r03_and_drought.py`, `week7_r06_and_real_maize.py`, `week8_ablation_and_errors.py`.
- **Ne yaptın:**
  1. **Poligonal B-Spline Green Doğrulaması (`F03`):** Yaprak dış konturunu B-spline eğriyle örneklendirip 2-noktalı Gauss-Legendre çizgi integraliyle iç alan integralini kıyasladın → 4 uluslararası grupta **`%97.94 – %99.37`** uyum (`≥ %95`).
  2. **Çift-Modlu Erken Stres İndeksi (`F04`, `Φ_stres`):** Yüksek frekanslı serilerde sirkadiyen genlik + 4B diverjans + sarkma + curl bileşenlerini, günlük (`Δt = 24 sa`) serilerde ise Nyquist gereği otomatik `γ = 0` makro-kinematik modu çalıştırdın:
     - `KOMATSUNA 4B test`: renk sararmasından **`+56.0 sa` önce (`F1 = 0.9508`, `0` kontrol yanlış alarmı)**.
     - Gerçek `Zenodo 10991581` Mısır `Trial 001`: renk alarmından **`+6 gün (+144.0 sa)` önce**.
  3. **`R03` CPU Hız Planı & `R06` Yoğun Örtüşme / Saksı Doygunluğu Çözümü:**
     - GPU olmayan CPU ortamı için `R03 DIS` motorunu (`p95 = 0.571 sn`, `2.37×` hızlı) birinci sınıf motor olarak entegre ettin.
     - `> %40` yoğun yaprak örtüşmesinde `TV-L1 + R06` (yaprak ucu/üst lob + IQR budanmış medyan) ile diverjans hatasını **`%25.11 → %13.80` (`-%45.04`)** düşürdün; `komatsuna_p03` saksı doygunluğu platosunda `F1`'i `0.0625 → 0.8158` düzeyine kurtardın.
  4. **Tablo 6.2 Kontrollü Ablasyon (`EXP-0`, `ABL-1..4`, `ABL-4-DIS`) & `Tip-1..4` Hata Taksonomisi:**
     - Gerçek `Aberystwyth` yaprak dokusu ve 4B `KOMATSUNA` üzerinde `B1` (ROI), `B2` (Retinex ışık eşitleme), `B3` (ileri-geri örtüşme güveni) ve `B4` (4B derinlik) bileşenlerini tek tek açıp etkisini ölçtün (`EXP-0` `EPE 5.947 px / MAE %57.76` → `ABL-4` **`EPE 0.530 px / MAE %4.39 / 4B MAE %1.08`**).
     - `Tip-1` (Örtüşme `-%80.8`), `Tip-2` (Yosun `%100` ret), `Tip-3` (Hızlı sıçrama `-%88.4`), `Tip-4` (Parlama `-%36.8`) kök neden tanı panelini ürettin.

---

## Adım 5 `[Masaüstü Arayüz, Multithreading, Önbellekleme, Stres Testi & Determinizm]`: Minimalist `PC GUI v2`, `S1–S8` Stres Bataryası ve `F01–Q02` Kabul Kapısı

- **Dosyalar:** `src/verification/week8_pc_gui_session.py`, `src/verification/week9_pc_gui_and_acceptance.py`, `scripts/launch_week9_pc_gui.py`, `scripts/evaluate_week9_acceptance_and_stress.py`.
- **Ne yaptın:**
  1. **Sözleşme ve Determinizm (`F05`):** Sinan'ın `src/m04/base.py` (`ExperimentReporterBase`) sözleşmesini `DesktopAnalysisSession` ile somutladın; tek kanonik serileştiriciyle CLI ve GUI çıktılarında **`%100 SHA-256`** bit-bit özdeşlik sağladın.
  2. **Minimalist Gerçek-Yapraklı `Tkinter` Arayüzü:**
     - Panel 1'e gerçek, boyasız ve en-boy oranı korunmuş (`_letterbox_rgb`) kamera fotoğrafını (`pair.img_t`) koydun; Windows `Segoe UI` Türkçe UTF-8 metin çizimi, 4 sade özet kart ve 2 sekme (`Görünüm` | `Karşılaştırma & Kayıtlar`) tasarladın.
     - Analizi arka plan iş parçacığına (`threading.Thread` + `queue.Queue`) taşıyarak pencere donmasını önledin; `Pillow` olmayan savunma bilgisayarları için saf Python `stdlib_PPM_P6` geri dönüşü yazdın (**uçtan uca çizim: `PIL p95 = 9.16–20.20 ms`, `PPM P6 p95 = 16.69–27.12 ms ≤ 200 ms`**).
  3. **Dayanıklılık (`S1–S8`) ve Eşzamanlı Kabul Matrisi (`7/7 GEÇTİ`):**
     - `8` bozuk/beklenmedik girdi senaryosunu (`S1..S8`, `0` çökme), ekip arkadaşlarının dosyalarına dokunmadan `M01–M04` `6/6` sözleşme duman testini ve ayrılmış `test` kümelerinde `F01–F05 / Q01–Q02` **`7/7 GEÇTİ`** doğrulamasını otomatikleştirdin.

---

## Adım 6 `[Dağılım-Dışı (Out-of-Distribution) Dış Veri Doğrulaması & Otomatik Raporlama]`: 2-Fazlı Harici Veri, Fotoğraf/Video İçe Aktarıcı ve Final PDF Hattı

- **Dosyalar:** `src/verification/external_validation.py`, `scripts/import_external_plant_data.py`, `scripts/build_final_report_pdf.py`, `docs/Birlestirilmis_Final_Teknik_Raporu.md`, `Birlestirilmis_Final_Teknik_Raporu.pdf`.
- **Ne yaptın:**
  1. **Genel Amaçlı Fotoğraf / Video İçe Aktarıcı (`import_external_plant_data.py`):** Herhangi bir ham `.jpg/.png` klasörünü veya `.mp4/.webm/.ogv/.avi` videosunu EXIF/dosya adı zamanı + otomatik `Δt` çıkarımıyla tek komutta standart `M01` şemasına dönüştürdün.
  2. **2-Fazlı Wageningen NPEC Kinoa (`24` gün, `2022-12-23 .. 2023-01-15`) & Wikimedia *Fittonia* (`3.5 sa` Canlanma):**
     - İlk pencere (`03–15 Oca`) en baştan kuruyan bitkileri gösterdiği için `24` günlük 2-fazlı pencereye geçtin:
       - **`Pasto` (`POT13` vs `POT09`):** Faz 1 `+%71.8` sağlıklı büyümede **`0` alarm** (ilk `10` gün) → Faz 2 `-%16.5` büzülmede **`TV-L1`** sararma zirvesinden önce **`288.0 sa`**'te kalıcı alarm (`Φ = 3.82`, Green `%99.45`); kontrolde `0` yanlış alarm.
       - **`Bastille` (`POT51` vs `POT38`):** Faz 1 `+%40.0` büyümede `0` kalıcı alarm → Faz 2 `-%21.3` büzülmede **`528.0 sa`**'te kalıcı alarm (`TV-L1 Φ = 12.68`, `Farnebäck Φ = 14.39`); hiç kurumayan `POT38` kontrolü `7.4×` yeşil alanla `0` yanlış alarm.
       - ***Fittonia albivenis* Sulama Canlanması (`3.5 sa`):** Hızlı dikleşmede birincil **`TV-L1`** motoru **`0` yanlış kalıcı alarm** (`Φ = 1.28 < 1.65`), polinom **`Farnebäck`** ise `0.58 sa`'te yanlış alarm (`Φ = 1.99`) üreterek `TV-L1` üstünlüğünü harici veride ayrıca doğruladı (`8/8` harici koşuda `%100 SHA-256`).
  3. **Birleştirilmiş 18 Sayfalık Final Teknik Raporu ve Tekrarlanabilir PDF Derleyici:**
     - Ahmet Eren ve Sinan'ın hiçbir dosyasına dokunmadan 3 ekip üyesinin 10 haftalık tüm bulgularını, `PC GUI v2` uygulama mimarisini, kasıtlı ekstrem harici doğrulamayı ve AI şeffaflık kaydını tek raporda birleştirdin; yeni `pip` paketi kurmadan `Pillow` + headless Microsoft Edge ile **18 sayfalık** (`12–18` sayfa şartına tam uyumlu) `Birlestirilmis_Final_Teknik_Raporu.pdf` üretim hattını kurdun.

---

## Hızlı Özet Kartı: Hoca "Senin Katkın Tek Paragrafta Ne?" Derse

> *"Ben projede 4 uluslararası veri setinin sızıntısız standart veri hattını ve `M01` ön-işleme motorunu (4 modaliteli ROI, `R05` kamera titreme telafisi, toprağa çıpalı ışık eşitleme, `ADR-01` toprak/sınır izolasyonu, `ADR-03` 4B derinlik temizliği ve `Q02` bozuk kare yalıtımı) geliştirdim. Ahmet Eren'in `M02` modülü için merkez-odaklı `T-VER-01` ve 4B sahne akışı doğrulamasını, ardından tüm `M01→M04` boru hattının entegrasyonunu, `R03/R06` risk planlarını, gerçek doku Tablo 6.2 ablasyonunu, `Tip-1..4` hata analizini, `F01–Q02` eşzamanlı kabul kapısını, minimalist gerçek-yapraklı `PC GUI v2` masaüstü uygulamasını, kasıtlı ekstrem 2-fazlı harici `NPEC Kinoa` + `Fittonia` doğrulamasını ve 18 sayfalık Birleştirilmiş Final Teknik Raporu PDF derleyicisini tamamladım."*
