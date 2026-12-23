# Zaman-Atlamalı (Time-Lapse) Görüntü Dizilerinde Elastik Optik Akış ve Kinematik Alan Analizi ile 4B Bitki Büyüme Dinamiği ve Erken Stres Tespiti

**Birleştirilmiş Final Teknik Raporu (10. Hafta Nihai Teslimatı)**

| Proje Künyesi | Detay |
|---|---|
| **Proje Ekibi** | **Ahmed Taha Özpınar** (`M01` & `T-VER-01` & Entegrasyon/`PC GUI v2`), **Ahmet Eren Aktaş** (`M02` & Deneyler & `T-VER-02`), **Sinan Kabak** (`M03–M04` & `F04` Stres Alarmı & `T-ROB-01`) |
| **Ders / Kapsam** | Bilgisayar Mühendisliği Bitirme / Seçmeli Tasarım I — 10 Haftalık Geliştirme ve Doğrulama Döngüsü |
| **Veri Stratejisi** | 4 Uluslararası Açık Benchmark Grubu (`Aberystwyth`, `KOMATSUNA 4B RGB-D`, `OPPD` & `Zenodo 10991581` NGB Mısır, `ChronoRoot 2.0 NIR`) + 5. Harici Doğrulama (2-Fazlı `Wageningen NPEC Kinoa`, `DOI: 10.1093/jxb/erag358` & `Wikimedia Fittonia` Canlanma) + `500` Çift Sentetik `T-VER-01` |
| **Nihai Doğrulama Durumu** | `F01–F05` & `Q01–Q02` Eşzamanlı Kabul Matrisi: **`7/7 GEÇTİ`** \| Otomatik Test Paketi (`pytest`): **`188 passed, 1 xfailed`** (`0` hata) |

---

## Yönetici Özeti

Bu rapor, değişken sera/laboratuvar aydınlatması ve yaprakların birbirini kısmen örtmesi (*self-occlusion*) altında, ardışık bitki görüntülerinden piksel düzeyinde gerçek yüzeysel büyüme hızını (diverjans) ve 3B yaprak açısal çöküşünü (turgor kaybını) nicel olarak ölçerek su/kuraklık stresini gözle görülür sararma (kloroz) oluşmadan **en az 24 saat önce** tespit eden 4 modüllü (`M01 → M02 → M03 → M04`) yazılım sisteminin 10 haftalık nihai mühendislik sonuçlarını sunar.

Proje boyunca *"yalnızca çalışan demo"* yerine ölçülebilir ve tekrarlanabilir mühendislik doğrulaması esas alınmıştır. Üç ekip üyesinin bağımsız sorumlulukları ve çapraz test görevleri aşağıda özetlenmiştir:

| Ekip Üyesi | Birincil Modül Sorumluluğu | Çapraz Test / Kod İnceleme Görevi | Temel Nihai Kanıtlar |
|---|---|---|---|
| **Ahmed Taha Özpınar** | **`M01`** (`src/m01/`): Çoklu-modalite veri hattı, Plant-ID sızıntısız bölme, ROI segmentasyonu, ışık eşitleme, `R05` hizalama + Sistem entegrasyonu, Tablo 6.2 ablasyon, `PC GUI v2`, harici NPEC Kinoa doğrulaması (`src/verification/`) | Ahmet Eren'in `M02` modülü için merkez-odaklı `T-VER-01` & `T-VER-01-4D` doğrulama testleri | Birleşik `test mIoU = 0.9306` (gama sapması `%0.178`), `ADR-01 -%64.77`, `R05 -%93.41`, `4B MAE %1.08`, `PC GUI v2` `PIL 20.20 ms` / `PPM P6 27.12 ms`, `%100 SHA-256`, `7/7` kabul |
| **Ahmet Eren Aktaş** | **`M02`** (`src/m02/`): Elastik optik akış motorları (`TVL1Engine`, `FarnebackEngine`), yerel kontrast normalizasyonu, parlama giderme, maske afin kaba-ince hizalama, toprak takası (`bg_swap`), ileri-geri güven haritası ve `48` çiftlik bileşen/yöntem deneyleri | Sinan'ın `M03` modülü için sayısal doğruluk çapraz testleri (`tests/test_m03_accuracy.py`, `18` test; 2 açık `xfail` ile raporlandı) | Adil karşılaştırma `TV-L1 tam EPE = 0.42 px` (`p = 0.0004`), `TAM` bileşen deneyi ortanca `%5.6`, gerçek `KOMATSUNA` (`295` çift) `Farnebäck tam IoU = 0.923`, `Q02` `11` test |
| **Sinan Kabak** | **`M03 & M04`** (`src/m03/`, `src/m04/base.py`): Kinematik diferansiyel operatörler (diverjans, curl, türev-sonrası maskeli yumuşatma, Green teoremi), NC State mısır kuraklık alarmı (`stres.py`) ve `ExperimentReporterBase` sözleşmesi | Ahmed Taha'nın `M01` modülü için karanlık/bozuk/eşik sınır dayanıklılık testleri (`tests/test_m01_capraz_sinan.py`, `12` test) | Maskeli yumuşatma (`PR #11`) ile düzgün olmayan büyümede en kötü hata `%7.9 → %0.07`; Green uyumu `≥ %99`; mısır Deneme 1 `+7 gün`, Deneme 3 piksel `F1 = 1.00` (güvenilir çift) / `0.86` (toplam); `M01` çapraz testi `12/12` |

---

## 1. Mühendislik Probleminin Tanımı, Kapsam ve 4B Kinematik Alan Formülasyonu

### 1.1 Çekirdek Problem ve Mevcut Yaklaşımların Yetersizliği

> **Teknolojiden Bağımsız Çekirdek Problem:** Değişken sera/laboratuvar aydınlatması ve yaprakların birbirini kısmen örtmesi (*self-occlusion*) altında, ardışık bitki görüntülerinden piksel düzeyinde gerçek yüzeysel büyüme hızını (diverjans) ve yaprak açısal çöküşünü (turgor kaybını) nicel olarak ölçerek, su veya besin stresini yaprakta gözle görülür renk değişimi (kloroz/sararma) oluşmadan **en az 24 saat önce** güvenilir biçimde tespit etmek.

Geleneksel bitki fenotipleme sistemleri iki temel zayıflık taşır:
1. **Gecikmeli Renk İndeksleri (`ExG`, `NDVI`, `CIE L*a*b*`):** Kuraklık başladığında hücre içi turgor basıncı ilk `6–12` saat içinde düşerek büyüme hızını ve sirkadiyen salınım genliğini bozarken, klorofil yıkımı (gözle görülür sararma) genellikle `48–72` saat veya daha sonra ortaya çıkar.
2. **2B İzdüşüm Yanılsaması:** Tek kameradan 2B maske alanı saymak, yaprağın kameraya doğru `15°` dikleşmesini `cos(15°) ≈ 0.966` oranında daralma (sahte küçülme) veya kameraya yaklaşmasını sahte büyüme olarak yorumlar.

Projede 10 haftalık kapsam; `M01–M04` çekirdek görüntü işleme ve doğrulama hattı, üç optik akış motorunun adil kıyaslaması (`Farnebäck`, `TV-L1`, `R03 DIS / Çok-Ölçekli TV-L1`), kontrollü ablasyon deneyleri, yapılandırılmış hata analizi ve etkileşimli masaüstü analiz uygulaması (`PC GUI v2` + CLI) olarak eksiksiz tamamlanmıştır.

### 1.2 4B Kinematik Alan ve Çift-Modlu Stres Formülasyonu

Ardışık `t` ve `t + Δt` kareleri arasında optik akışla elde edilen piksel yer değiştirmesi `d(x, y) = (Δx, Δy)` `[px]` ve zaman-normalize 2B hız alanı `V(x, y) = (u, v) = (Δx/Δt, Δy/Δt)` `[px/saat]` ile derinlik sensöründen akışla takip edilen materyal noktanın Lagrangian derinlik değişimi `Δz_Lag = Z_{t+1}(x + Δx, y + Δy) − Z_t(x, y)` birleştirilir. `Z ≤ 0` delikleri ve `3 px` sınır uçuşan pikselleri (*flying pixels*) elendikten sonra yaprak maskesi üzerinde metrik RANSAC düzlem uydurma (`Z(x, y) = a_m x + b_m y + c`, eğim normali `cos θ = 1 / √(1 + a_m² + b_m²)`) uygulanır:

1. **Perspektif ve Eğim Düzeltmeli Gerçek 4B Büyüme Hızı (`[saat⁻¹]`):**
   `∇ · V_2B = ∂u/∂x + ∂v/∂y`
   `(∇ · V)_gerçek = ∂u/∂x + ∂v/∂y + 2·Δz_Lag / (z_0 · Δt) − Δ(ln cos θ) / Δt`
2. **Açısal Burkulma / Kıvrılma Şiddeti (`Curl`, `[saat⁻¹]`):**
   `|∇ × V|_z = |∂v/∂x − ∂u/∂y|`
3. **Poligonal / B-Spline Green Teoremi İç Tutarlılığı (`F03`, `ADR-04`):**
   `∬_Ω (∇ · V) dA = ∮_∂Ω (u dy − v dx)` (örtüşmeyen `C(x, y) = 1` üst yaprak konturunda 2-noktalı Gauss-Legendre çizgi integrali ile işaretli üçgenleme kuadratürü uyumu `≥ %95`).
4. **Boyutsuzlaştırılmış 4B Turgor Çöküş ve Sirkadiyen Stres İndeksi (`Denklem 3`):**
   `Φ_stres(t) = −α·Z(∇ · V_24sa) − γ·Z(A_sirk(t)) + β·Z(Δz_Lag / (z_0 · Δt)) + λ·Z(|∇ × V|_z)`

Burada `Z(X_t) = (X_t − μ_ref) / (σ_ref + ε)` eşzamanlı sağlıklı kontrol grubuna (veya sulama kesimi öncesi ilk `48` saatlik kalibrasyon periyoduna) göre boyutsuzlaştırma operatörüdür. Günlük (`Δt = 24 sa`) örnekleme periyotlu veri setlerinde (`OPPD`, `Zenodo 10991581` mısır, `NPEC Kinoa`) Nyquist örnekleme teoremi gereği otomatik olarak `γ = 0` makro-kinematik moda geçilir. Gece boşluklu serilerde (`Aberystwyth`) `24` saatlik eş-faz (`I_t → I_{t+24sa}`) çifti sirkadiyen perspektif salınımını analitik olarak sıfırlar.

---

## 2. Veri Stratejisi, Sızıntısız Bölme Protokolü ve Standart Veri Hattı

Proje, veri toplama gecikmesi ve kalibrasyon belirsizliği yaşamadan literatürle kıyaslanabilir kanıt üretmek üzere **4 uluslararası açık erişimli benchmark veri grubunu** ve 10. haftada eklenen **5. harici (dağılım-dışı) açık kuraklık veri setini** kullanmıştır:

| Veri Grubu & Kaynak | Modalite, Çözünürlük ve Örnekleme (`Δt`) | Bölme Manifestosu (`dev / val / test`) | Projedeki Rolü ve Özel Uygulama Notu |
|---|---|---|---|
| **1. Aberystwyth Leaf** (`Zenodo 168158`, UK) | `RGB`, `2560×1920` tepsi → `20` × `380×380` ROI; `Δt = 0.25 sa` (gece boşluklu) + `RGBA` GT | `aberystwyth_20pots_split.json` (`12 / 4 / 4` saksı) | `F01` sıfır-ayar çapraz testi, `R05` ECC titreme telafisi, `ADR-01`, `R02` SNR, `24 sa` eş-faz ve Tablo 6.2 ablasyonu |
| **2. KOMATSUNA RGB-D** (`Kyushu Univ.`, Japonya) | `4B RGB-D` (`16-bit mm`, `0.124987 mm/birim`) + örnek GT maske; `Δt = 4.0 sa`, `10` gün (`300` kare) | `komatsuna_5plants_split.json` (`3 / 1 / 1` bitki; `p01` test) | `F01` `dev` kalibrasyonu, `4B` sahne akışı (`ADR-03`), `M02` gerçek veri `295` çift deneyi, `M03` Green vs diverjans ve `F04` kuraklık (`+56 sa`) |
| **3. OPPD & NC State Mısır** (`Zenodo 7501825` & `10991581`) | `OPPD` `RGB` (`100` kare, `1:1` sabit tuval) + NC State `NGB` (`R=NIR, G, B`) yan-görünüm mısır (`Δt = 24.0 sa`, `γ = 0`) | `oppd_unl_sideview_split.json` & `maize_sideview_real_split.json` (`p02/p03` merkez test) | `UNL-CPPD` portalının `HTTP 404` vermesi nedeniyle açık erişimli `Zenodo 10991581` `HTTP-Range` ile bellek içi çekildi; `F04` erken stres (`Trial 001` ve `Deneme 3`) |
| **4. ChronoRoot 2.0** (`CONICET` / HuggingFace) | Tek-kanallı `NIR` (`2464×3280`) arkadan aydınlatmalı agar Petri plakaları (`36` kare) | `chronoroot_cvppp_split.json` (`8 / 2 / 2` dizi; `3` test plakası) | `ExG` bypass ile arkadan aydınlatmalı `NIR` çapraz genelleme (`fg_ratio > 0.45` polarite terslenmesi çözümü) |
| **5. Harici Doğrulama: 2-Fazlı Wageningen NPEC Kinoa** (`DOI: 10.1093/jxb/erag358`, `CC BY 4.0`) & **Wikimedia *Fittonia albivenis*** (`CC BY-SA 3.0`) | Kinoa: `24` gün (`2022-12-23 .. 2023-01-15`, `Δt = 24 sa`) Faz 1 sağlıklı büyüme → Faz 2 kuruma (`Bastille` & `Pasto` + hiç kurumayan kontrol); *Fittonia*: `3.5 sa` (`19` kare) sulama sonrası turgor canlanması | Tamamen proje dışı (*Out-of-Distribution*) doğrulama | Sıfır ayar ile hem büyümeden kurumaya geçişte erken kuraklık alarmı hem de sağlıklı kontrol / sulama canlanmasında `0` yanlış alarm doğrulaması |

### Veri Sızıntısı Önleme ve Yetim Maske (`mask_0006.png`) Kök Neden Keşfi
- **Plant-ID Disjoint Split (`src/m01/splitter.py`):** Aynı bitkinin farklı saat veya açı (`0°`/`90°`) kareleri kesinlikle aynı bölmede tutulmuş ve `verify_no_leakage` ile otomatik doğrulanmıştır.
- **Standart Dizin Şeması (`src/m01/schema.py`):** Tüm veri setleri `data/processed/{dataset}/{plant_id}/` altında `rgb_XXXX.png`, `depth_XXXX.png`, `mask_XXXX.png` ve `timestamps.csv` yapısına dönüştürülür.
- **Yetim Maske Düzeltmesi (Hafta 9):** `Aberystwyth test mIoU` değerinin bir koşuda beklenmedik biçimde `0.8971`'e düşmesi araştırıldığında, `write_standard_plant_sequence` fonksiyonunun eski 7-karelik dönüştürmeden kalan akşam `mask_0006.png` dosyasını silmeden yeni 9-karelik sabah `rgb_0006.png` üzerine yazdığı bulunmuştur. Yazım öncesi temizlik ve `test_write_standard_plant_sequence_removes_stale_files` regresyon testi eklendikten sonra `Aberystwyth test mIoU` **`0.9364`** değerine dönmüştür.

---

## 3. Modüler Sistem Mimarisi, Resmi Sözleşmeler ve ADR Kararları

Sistem, modüller arasında bozuk veya kalibrasyonsuz tensör aktarımını yasaklayan `src/common/contracts.py` (`dataclass(slots=True)`) ve `src/common/errors.py` hata hiyerarşisi üzerine inşa edilmiştir:

```text
RawFramePair (RGB/RGB-D/NGB/NIR + Δt)
   │  [Fail-Safe: ERR_INVALID_FRAME / ERR_CORRUPT_INPUT / ERR_RESOLUTION_MISMATCH]
   ▼
M01: Ön-İşleme, Çoklu-Modalite ROI, R05 Hizalama & Işık Eşitleme (src/m01/)
   │  ──► M01Output (norm_t, norm_t1, mask_t, eroded_mask_t, depth_t, z0_mm)
   ▼
M02: Elastik Optik Akış & Güven Haritası (src/m02/: TVL1Engine | FarnebackEngine | R03 DIS)
   │  ──► M02Output (flow_px, velocity_px_per_h, confidence_map C(x,y), delta_z_lag)
   ▼
M03: Kinematik Türev, Maskeli Yumuşatma, Poligonal Green & Stres Analizi (src/m03/)
   │  ──► M03Output (divergence_map, curl_map, mean_growth_rate, green_agreement, Φ_stres)
   ▼
M04: Deterministik Raporlayıcı & Giydirilmiş PC GUI v2 (src/m04/base.py + week9_pc_gui)
   │  ──► Bit-Bit Özdeş (SHA-256) JSON/CSV/PNG + 2 Sekmeli Tkinter Arayüzü
```

### Mimari Karar Kayıtları (`ADR-01 .. ADR-04`) ve 10 Hafta Sonu Deneysel Kanıtları

| ADR | Problem ve Seçilen Karar | 10 Hafta Sonu Ölçülen Deneysel Kanıt |
|---|---|---|
| **`ADR-01`** *(Sınır & Toprak İzolasyonu)* | Yaprak-toprak süreksizliği türevde sıçrama ve akışta frenleme yapar. **Karar:** Akış öncesi `5 px` Gauss geçişli yumuşak toprak nötrleme (`M01`) + toprak takası (`M02 bg_swap`) + akış sonrası `2 px` sınır erozyonu. | Gerçek `Aberystwyth` rozetlerinde sınır diverjans RMSE **`-%64.77`** (`0.3170 → 0.1109`, eşik `≥ %40`); `TVL1Engine` Aberystwyth `MAE`: `%8.4 → %0.81`; `M02` zincirinde `bg_swap` büyüme hatasını `%11.5 → %6.7`'ye düşürdü. |
| **`ADR-02`** *(Adaptif Zaman Adımı)* | `15 dk` aralıkta hareket `< 0.2 px` kalıp gürültüde ezilir; çok büyük adımda akış bozulur. **Karar:** Ortalama yer değiştirmeyi `1.0–4.0 px` bandına taşıyan dinamik adım (`select_adaptive_stride_k` & `select_frame_step`). | `Aberystwyth` `15 dk` (`k=1`) `SNR = 1.98x (< 2.0)` → `k=4` (`1 sa`) `7.09x`, `k=8` (`2 sa`, `1.21 px`) **`13.72x`**. Hızlı salınımda örtüşme artarsa `k = 1`'e geri dönülür. |
| **`ADR-03`** *(4B Derinlik & Eş-Faz)* | Derinlik tüm setlerde yoktur ve monoküler derinlik ölçek kayması yapar. **Karar:** RGB-D'de `RANSAC` düzlem + `Δz_Lag`; kaymalı derinlikte durağan arka plan En Küçük Kareler çıpalaması (`Z* = s·Z + d`); gece boşluğunda `24 sa` eş-faz (`I_t → I_{t+24sa}`). | Arka plan derinlik çıpalaması `RMSE` hatasını `243.23 mm → 1.68 mm` (`< 1.8 mm`) düşürdü; `T-VER-01-4D`'de `12°` eğilme + `10 mm` sarkma hatası `%121.68 → %1.08–%1.89` oldu; `12.38 sa` gece boşluğu aşıldı. |
| **`ADR-04`** *(Türev & Basamaklama)* | Sonlu farklar gürültüyü büyütür; normal Gauss yumuşatma toprağı ortalamaya katar. **Karar:** Gradyan/güven ağırlıklı `WLS` afin hız gradyanı (`M01–M03` köprüsü), **önce türev sonra maskeli Gauss yumuşatma** (`M03` `PR #11`) ve B-spline Poligonal Green doğrulaması. | `WLS` öz-doğrulama hatası `%0.425` (sentetik) / `%0.817` (gerçek KOMATSUNA); Sinan'ın türev-sonrası maskeli yumuşatması düzgün olmayan büyümede en kötü hatayı **`%7.9 → %0.07`**'ye düşürdü; 4 grupta Green uyumu **`%97.94 – %99.37`**. |

---

## 4. Çekirdek Modül Tasarımları ve Bireysel Mühendislik Katkıları

### 4.1 `M01`: Çoklu-Modalite Veri Hattı, ROI Segmentasyonu, Işık Eşitleme ve `R05` Hizalama *(Ahmed Taha Özpınar)*

`src/m01/` (`preprocessing.py`, `tray_cropper.py`, `depth_anchoring.py`, `drought_pipeline.py`, `schema.py`, `splitter.py`) tüm zaman-atlamalı dizileri deterministik biçimde hazırlar:

- **Giriş Kalite Kapısı (`Q02`):** Şekil/`NaN` kontrolü, `dt > 2× periyot` reddi, gece karesi (`μ < 15.0`) ve LED aşırı pozlama (`μ ≥ 248.0` veya `%85` doygun piksel) reddi, `< %1` bebek fide/boş saksı ayrıştırması ve `Laplacian var < 12.0` odak bulanıklığı tanısı (`blur_warning`).
- **Dört Modaliteli ROI Segmentasyonu:**
  - `RGB`: `%70 ExG + %30 CIE L*a*b*` yeşillik skoru + Otsu + fiziksel klorofil bekçisi (`G > 1.04R, 1.08B`) + bağlı bileşen/merkez Öklid kısıtı ile `Tip-2` yosun reddi (`%100`, `mIoU: 0.8031 → 0.9606`).
  - `NGB` (`Zenodo 10991581` mısır): `NDVI_NGB = (NIR − B) / (NIR + B) ≥ 0.22`, `min_nir ≥ 42`, üst `%12` LED raf kesimi.
  - `NIR` (`ChronoRoot 2.0`): Arkadan aydınlatmalı Petri plakalarında `fg_ratio > 0.45` polarite terslenmesi + yerel arka plan zarfı (`local_bg − blur`) ile koyu fidelerin ayrıştırılması.
  - `4B RGB-D` (`KOMATSUNA`): `Z ≤ 0` ve `3 px` sınır *flying-pixel* temizliği + `48 sa` kalibrasyonlu `z_0` (`516.5–531.6 mm`).
- **Aydınlatma Normalizasyonu ve `R05` Hizalama:** `R, G, B ≥ 250` speküler parlamalar Telea *inpainting* ile yamalanır (`Tip-4`). Bitki maskesi genişletilerek dışlandıktan sonra yalnızca durağan saksı/toprakta `ECC` (`ORB+RANSAC` yedekli) uygulanır; `1.9503 px` yapay kamera titremesi **`0.1285 px`**'e (`-%93.41`) bastırılmıştır. Arka plan çıpalı gama/kazanç + sınır-korumalı `LAB Retinex/CLAHE` (`clipLimit=1.8`) ile gama parlaklık sapması **`%0.178`** (`≤ %5.0`) düzeyinde tutulmuştur. `≥ 768 px` HD karelerde yalnızca yüksek çözünürlük dalına izole edilen `256`-girişli LUT + `0.5×` piramit hızlandırmasıyla `< 768 px` sonuçları bit-bit korunurken `Q01` (`≤ 1.80 sn`) sağlanmıştır.

| `F01` Gerçek Benchmark Doğrulaması | Bitki / Kare | Ortalama `mIoU` (`≥ 0.92`) | Gama Sapması (`≤ %5.0`) | Şeffaflık Notu |
|---|---|---|---|---|
| **KOMATSUNA (`DEV / VAL / TEST`)** | `5` bitki / `300` kare | **`0.9223`** (`dev 0.9249`, `val 0.9244`, `test 0.9133`) | **`%0.612`** | `p01` test sol kenar yeşil boru (`Tip-2`) test sızıntısı önlemek için değiştirilmedi |
| **Aberystwyth (`DEV / VAL / TEST`, Sıfır-Ayar)** | `20` saksı / `140` ROI | **`0.9420`** (`dev 0.9419`, `val 0.9507`, **`test 0.9364`**) | **`%0.072`** | KOMATSUNA `dev` eşikleri hiç değiştirilmeden aktarıldı; boş saksılar `0` çökme |
| **Birleşik Nihai `TEST` (`F01` Kabul Kapısı)** | Ayrılmış `test` | **`0.9306`** (**GEÇTİ**) | **`%0.178`** (**GEÇTİ**) | `week9_f01_q02_acceptance_matrix.csv` |

### 4.2 `M02`: Elastik Optik Akış Motorları, Kaba-İnce Hizalama, Toprak Takası ve Güven Haritası *(Ahmet Eren Aktaş)*

`src/m02/` (`engines.py`, `flow.py`, `synth.py`, `procedural.py`, `scenarios.py`, `ablation.py`, `compare.py`) modülü `M01Output → M02Output` sözleşmesini uygular; toprak piksellerinde akış kesin olarak sıfırlanır (`ADR-01`). Önerilen **"TAM"** yapılandırmadaki her bileşen, ayarda hiç kullanılmamış test tohumlarında deneysel olarak kanıtlanmıştır:

| `M02` Bileşeni | Teknik Uygulama | Ölçülen Etki ve Mühendislik Gerekçesi |
|---|---|---|
| **Çekirdek Akış Motorları** | `TVL1Engine` (`λ = 0.5`), `FarnebackEngine` ve CPU yedek `R03DisOpticalFlowEngine` | `TV-L1` kenarları korur; adil karşılaştırmada tam yapılandırmayla `Farnebäck`'ten anlamlı derecede iyi (`EPE 0.42` vs `0.56 px`, `p = 0.0004`) |
| **Yerel Kontrast Normalizasyonu** | `preprocess("norm")` (`σ = 12`) | `TV-L1` parlaklık değişimine çok duyarlı: ışık değişiminde hata **`8.7 → 0.16 px`** |
| **Parlama Giderme (`Tip-4`)** | `remove_glare`: `V ≥ 230` ve `S ≤ 60` pikseller çevresinden doldurulur | Islak yaprak yansımalarında gradyan kaybını önler (Hafta 3 senaryosunda `EPE 1.20 px` vs Farnebäck `1.77 px`) |
| **Kaba-İnce Ön-Hizalama (`Tip-3`)** | `compute_flow_prealigned`: maskelerden afin `A`, ardından artık akış `F(x) = A(x + r(x)) − x` | Büyük harekette hata **`2.3–3.7 → 0.27 px`** (`EPE 5.2 → 0.2 px`); ayrıca `TV-L1`'i **`~5×` hızlandırır** (`p95: 8.45 → 1.42 sn`) |
| **Toprak Takası (`bg_swap`)** | Hizalanmış `kare2`'nin toprağına `kare1`'in (ışığı uydurulmuş) kendi toprağı konur | Ön-hizalamanın durağan toprağı çekerek kenarda eksik büyüme üretmesini önler: zincir büyüme hatası **`%11.5 → %6.7`** (`p = 0.006`) |
| **İleri-Geri Güven Haritası (`B3`)** | `‖F(x) + B(x + F(x))‖₂ < 0.5 + 0.05·‖F‖`; ikili (`binary`) ve sürekli (`soft`, `0–1`) mod | Üst üste binen yaprakta kapanan noktaların **`%82–%89`**'unu yakalar; güvensiz noktaların hatası `3.5–4×` daha yüksek; `soft` güven `AUSE`'yi **`0.152 → 0.098`** iyileştirir |
| **Adaptif Kare Aralığı (`ADR-02`)** | `select_frame_step`: yaprak hareketi `1–4 px` olacak adımı seçer | `< 1 px` gürültüye, `> 4 px` doğrusal akış bozulmasına karşı koruma |

### 4.3 `M03`: Kinematik Diferansiyel Operatörler, Maskeli Yumuşatma ve Erken Su Stresi Alarmı *(Sinan Kabak)*

`src/m03/` (`kinematics.py`, `analyzer.py`, `stres.py`) modülü, akış vektör alanından büyüme hızı (`div = ∂u/∂x + ∂v/∂y`), dönme (`curl = ∂v/∂x − ∂u/∂y`), sınır akısı (`green_check`) ve günlük kuraklık stres alarmı üretir:

1. **Türev-Sonrası Maskeli Gauss Yumuşatma (`PR #11`, `_maskeli_yumusat`):** Ahmet Eren'in `tests/test_m03_accuracy.py` çapraz testinde, klasik `σ = 2` Gauss yumuşatmanın yaprak kenarındaki sıfır toprak hareketini ortalamaya katarak düzgün olmayan büyümede `%5.5` ortalama (`%7.9` en kötü — `F03` ihlali) hata ürettiği keşfedilmiştir. Sinan, önce merkezi fark (`np.gradient`) alıp ardından en dış halka hariç yalnızca yaprak pikselleriyle normalize maskeli yumuşatma (`G * (h · m) / G * (m)`) uygulayarak en kötü hatayı **`%7.9 → %0.07`**'ye (ortalama **`%0.03`**) indirmiş ve açığı tamamen kapatmıştır.
2. **Green Teoremi ve `R01` Sınırdan Ölçüm Kanıtı:** Cevabı bilinen kayma, büyüme (`α ∈ {0.01, 0.025, 0.05}`), dönme ve küçülme alanlarında `green_check` uyumu `≥ %99` çıkmıştır. Yaprağın iç `%75`'i sıfırlandığında (`R01` dokusuz iç senaryosu) içeriden ortanca `0` verirken sınırdan Green ölçümü doğru büyümeyi korumuştur. Gerçek `KOMATSUNA bitki 1` (`51` çift, `~9` günde `13×` alan) üzerinde elle çizilmiş maske referansına (`1.36 %/sa`) kıyasla **sınırdan Green (`1.26 %/sa`, `%7` fark, `r = 0.72`)**, içeriden diverjanstan (`1.15 %/sa`, `%15` fark, `r = 0.58`) daha başarılı çıkmıştır.
3. **NC State Mısır Kuraklık Alarmı (`src/m03/stres.py`) ve Yüzde → Piksel Keşfi:** `Zenodo 10991581` `NGB` kamerada canlılık `(NIR − B)/(NIR + B)` ve gövdeye bağlı tek-kare ölçümüyle çıkarılmıştır. Susuz bitkinin günlük büyümesi, eşzamanlı sulanan kontrolün `(1 − 0.15)` katının altına **üst üste 2 gün** düşerse alarm üretilir:
   - **Deneme 1 (`10` gün, kuraklık 1. gün):** Güvenilir `2–3` çiftinde büyüme alarmı 2. gün çalmış, renk alarmı 10 gün boyunca gelmemiştir (**en az `+7 gün` erken tespit**).
   - **Deneme 3 (`17–22 Aralık 2020`, kuraklık `20 Aralık`):** Başlangıçta `3.` kontrol bitkisi `2.` bitkinin yarısından küçük olduğu (`15.278` vs `36.290 px`) için aynı `~7.000 px` büyüme küçük bitkide `%50`, büyük bitkide `%19` görünmüş ve yüzde karşılaştırması `19 Aralık`'ta **yanlış alarm** üretmiştir. `gunluk_buyume_miktari` (piksel büyüme karşılaştırması) eklendiğinde kuraklık öncesi oranlar `0.92` ve `0.99`'a düzelmiş, alarm tam `22 Aralık`'ta doğru çalmış ve **güvenilir `2–3` çiftinde `F1 = 1.00`** (`7` aralıklı toplamda `F1 = 0.86`, duyarlılık `1.00`, renk alarmı gelmeden önce) elde edilmiştir.

![M03 Türev-Sonrası Maskeli Yumuşatma İyileşmesi (PR #11)](gorseller_sinan/3_maskeli_yumusatma.png)

![NC State Mısır Deneme 3 Yaprak Alanları](gorseller_sinan/1_deneme3_alan.png)

![Mısır Deneme 3 Yüzde vs Piksel Büyüme Karşılaştırması](gorseller_sinan/2_yuzde_piksel.png)

### 4.4 `M04`: Giydirilmiş Masaüstü Analiz Arayüzü (`PC GUI v2`) ve Determinizm *(Sinan Kabak Sözleşmesi & Ahmed Taha Özpınar Uygulaması)*

Sinan Kabak'ın `src/m04/base.py` (`ExperimentReporterBase`) arayüzünü somutlayan `DesktopAnalysisSession` ve giydirilmiş 2 sekmeli `Tkinter` masaüstü uygulaması (`src/verification/week9_pc_gui_and_acceptance.py`, `scripts/launch_week9_pc_gui.py`), hiçbir harici GUI çerçevesi kurulumu gerektirmeden 4 benchmark grubu + harici NPEC Kinoa hazır serilerini ve 3 akış motorunu (`Farnebäck`, `TV-L1`, `R03 DIS`) yönetir:

- **Sekme 1 (Canlı 4-Panel Gösterge):** Sol üstte B-spline Green konturlu ROI ve `WARN_LOW_CONFIDENCE` rozeti, sağ üstte ölçekli akış vektörleri, sol altta dikey `TURBO` renk barlı 4B diverjans ısı haritası, sağ altta sol eksende büyüme eğrisi ve sağ eksende `Φ_stres(t)` erken stres skoru (`1.65` kırmızı kesikli alarm çizgisi + `≥ 6 sa` gece boşluğu gri şeridi); `Play/Pause` ve `←/→/Space` kısayolları.
- **Sekme 2 (Canlı 3-Motor & Atlanan Kareler):** Üç motorun canlı karşılaştırma tablosu ve `M01` tarafından atlanan karelerin (`skipped_steps`) şeffaf hata kodları.
- **Uçtan Uca `Tkinter` Çizim Süresi (`F05 ≤ 200 ms`, `40` kare, `80` geçiş):** Yalnızca önbellek getirme `p95 = 0.097 ms`; gerçek `tk.Tk()` penceresinde uçtan uca widget yeniden çizimi **`PIL.ImageTk` ile `p95 = 20.20 ms`**, Pillow kurulu olmayan makineler için saf standart kütüphane **`stdlib_PPM_P6` ile `p95 = 27.12 ms`**.
- **`%100 CLI == GUI SHA-256` Eşliği:** `DeterministicMVPReporter` tek kanonik serileştiricisi üzerinden 3 motor, 4 benchmark grubu ve harici NPEC Kinoa serilerinde bit-bit özdeş JSON/CSV çıktıları üretilir.

![PC GUI v2 Giydirilmiş 4-Panel Arayüzü (KOMATSUNA 4B Kuraklık)](gorseller_final/4_pc_gui_v2_arayuz.png)

---

## 5. Verification vs. Validation, Üçlü Çapraz Test Matrisi ve Dayanıklılık (`Q02`)

### 5.1 Matematiksel Doğrulama (`Verification`) ve Gerçek Kullanım Geçerlemesi (`Validation`)
- **Verification (`T-VER-01` & `T-VER-01-4D`):** Yaprak kütle merkezi `x_c` etrafında `x' = x_c + (1 + α)(x − x_c)` dönüşümüyle sol-üst köşe kaynaklı küresel öteleme sıfırlanmış, teorik `∇ · V = 2α` hedefi `WLS` ile `%0.425` (sentetik) / `%0.817` (gerçek KOMATSUNA) hatayla geri elde edilmiştir. 4B perspektif/eğim senaryosunda (`10 mm` sarkma + `12°` eğilme) ham 2B `%121.68` sahte küçülme hatası 4B düzeltmeyle **`%1.08–%1.89`**'a inmiştir. Gerçek serilerde B-spline Poligonal Green sınır akısı uyumu **`%97.94 – %99.37`** (`≥ %95`) ölçülmüştür.
- **Validation (`T-VAL-01`):** `KOMATSUNA 4B` (`test`: `+56.0 sa, F1 = 0.9508`; `val`: `+104.0 sa, F1 = 0.9667`), gerçek `Zenodo 10991581` mısır (`Trial 001` `+6 gün / +144.0 sa`; `Deneme 3` piksel `F1 = 1.00 / 0.86`) ve dağılım-dışı **Wageningen NPEC Kinoa** (`Bastille` & `Pasto`, `0` kontrol yanlış alarmı) serilerinde erken uyarı geçerlenmiştir.

![Gerçek KOMATSUNA ve Aberystwyth Üzerinde B-Spline Poligonal Green Doğrulaması](gorseller_final/1_mvp_green_dogrulama.png)

### 5.2 Üçlü Çapraz Test Matrisi ve `Q02` Stres Bataryası (`188 passed, 1 xfailed`)

| Çapraz / Dayanıklılık Test Paketi | Yazan → Sınanan | Kapsam ve Sınır Senaryoları | Sonuç ve Kapatılan Açıklar |
|---|---|---|---|
| **`tests/test_t_ver_01_simulator.py`** (`8` test) & `evaluate_m02_verification.py` | Ahmed Taha → Ahmet Eren (`M02`) | `500` çiftlik sentetik büyüme/eğilme, `4B` sarkma, `R01` merkez/kenar oranı, `M01 → M02` sözleşmesi | **Geçti (`8/8`)** — `ADR-01` yumuşak toprak nötrleme ile `TVL1Engine` hatası `%8.4 → %0.81` indirildi |
| **`tests/test_m03_accuracy.py`** (`18` test) | Ahmet Eren → Sinan (`M03`) | Düzgün ve düzgün olmayan büyüme, `M01 → M02 → M03` zincir doğruluğu | **`17 passed, 1 strict xfailed`** — Kenar yumuşatma açığı Sinan'ın `PR #11` maskeli yumuşatmasıyla (`%7.9 → %0.07`) kapandı; zincir `M02` açığı şeffaf `xfail` |
| **`tests/test_m01_capraz_sinan.py`** (`12` test) | Sinan → Ahmed Taha (`M01`) | İkinci karanlık kare, eşik altı (`~13`) ve üstü (`~20`), `Inf`, boş kare, boyut farkı, bembeyaz kare, `dt ≤ 0`, yarım JPEG, yanlış uzantı | **Geçti (`12/12`)** — `0` çökme, tüm hata kodları doğru, açık bulunmadı |
| **`tests/test_m02_week10.py`** (`11` test) | Ahmet Eren (`M02` `Q02`) | Boyut uyuşmazlığı (`ERR_RESOLUTION_MISMATCH`), `NaN/Inf` (`ERR_CORRUPT_INPUT`), siyah/düz kare (`güven=0` + `WARN_LOW_CONFIDENCE`), boş/1-px maske, gri kare | **Geçti (`11/11`)** — Anlamsız kare sessizce "hareket yok" diye geçirilmiyor |
| **`S1–S8` Stres Bataryası & Ekip Duman Testi** (`test_week9_gui_and_acceptance.py`) | Ahmed Taha (Tüm Sistem) | Eksik `timestamps.csv`, dizi ortası `0`-bayt/bozuk PNG yalıtımı, karanlık + LED `255`, `6 sa` boşluk, farklı çözünürlük, `RGB-D` delik, bulanıklık+yosun, `NaN/Inf` `M04` | **`8/8` stres + `6/6` ekip `M01–M04` duman testi GEÇTİ (`0` çökme)** |
| **Tüm Depo Otomatik Test Paketi** | Tüm Ekip (`23` test dosyası) | `M01`, `M02`, `M03`, `T-VER-01`, Hafta 5–9 ve Harici Doğrulama (`test_external_validation.py`) | **`188 passed, 1 xfailed`** (`0` failure, `117 sn`) |

---

## 6. Kapsamlı Deneysel Değerlendirme, Ablation Study ve Çapraz / Harici Genelleme

### 6.1 Adil Yöntem Karşılaştırması ve Veri Bağımlılığı Sentezi

Tüm motorlar aynı donanım, sabit tohum (`seed = 42`) ve ayarda hiç kullanılmamış test kümeleri üzerinde her bileşen iki yönteme de ayrı ayrı verilerek kıyaslanmıştır. Proje sonunda üç farklı veri rejiminden son derece önemli ve tutarlı bir mühendislik bulgusu elde edilmiştir:

| Deney Ortamı ve Veri Kümesi | `Farnebäck` (Ham → Tam) | `TV-L1` (Ham → Tam / Yöntem A) | `R03 DIS` / `C-Planı` (Yöntem B) | Temel Mühendislik Bulgusu |
|---|---|---|---|---|
| **Ahmet Eren — `48` Prosedürel Çift (`1` iş parçacığı, Hafta 6)** | `EPE: 0.90 → 0.56 px` (`p95 0.07 sn`) | **`EPE: 2.19 → 0.42 px`** (`p95 1.14 / 1.21 sn`, `p = 0.0004`) | — | `TV-L1` tek başına zayıf; bileşenlerle `Farnebäck`'ten anlamlı derecede üstün; sonuçlar bulut ve yerel PC'de 3 basamağa kadar aynı |
| **Ahmed Taha — Ayrılmış `Aberystwyth test` (`21` gerçek rozet, `380×380`, Hafta 6)** | Saf `EPE 0.754 px`, `MAE %21.55` (Ham); Tam `EPE 0.511 px`, `MAE %3.95` (Hafta 7) | **`Saf EPE 0.177 px`**, **`MAE %2.02`**, `p95 1.356 sn` | **`DIS: 0.098 px, MAE %1.72, p95 0.571 sn`** \| `C-Planı λ=0.35: MAE %1.30` | Yüksek çözünürlüklü dokulu yaprakta `TV-L1` ve `R03 DIS` açık üstün; `DIS` `2.37×` daha hızlı; yoğun örtüşmede (`R06`) `TV-L1` tek güvenilir motor |
| **Ahmet Eren — Gerçek `KOMATSUNA` (`5` bitki, `295` çift, `190×166 px`, Hafta 9)** | **Maske taşıma `IoU: 0.923`**, **`r = 0.85`**, toplam büyüme **`3.33`** (gerçek `3.61`), `p95 0.25 sn` | Maske taşıma `IoU: 0.880`, `r = 0.52`, toplam büyüme `1.90` (`48/295` sıfır akıştan kötü) | — | **Kritik Sentez:** Düşük çözünürlüklü ve az desenli `KOMATSUNA` yapraklarında `Farnebäck (TAM)` `TV-L1`'den üstün (`Wilcoxon p < 10⁻⁴³`). Tek evrensel en iyi motor yoktur; seçim geliştirme bitkilerinde yapılmalı ve `PC GUI v2` üç motoru da sunmalıdır |

### 6.2 İki Tamamlayıcı Ablation Study (Rapor Tablo 6.2)

#### A. Gerçek Yaprak Dokusu ve 4B RGB-D Üzerinde Kontrollü Tablo 6.2 Ablasyonu *(Ahmed Taha Özpınar — Ayrılmış `test`, `seed = 42`)*

| Deney Kodu | Motor | `B1` ROI | `B2` Retinex | `B3` Örtüşme | `B4` 4B | Gama+Eğilme `EPE [px]` | Div. `MAE [%]` | Toprak Sahte Div. Düşüşü | `Tip-1` Örtüşme `MAE` | 3B Sarkma+12° `MAE` | Kuraklık `ΔSaat` / `F1` | `1024px` `p95 [sn]` |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **`EXP-0`** | `Farnebäck` | Kapalı | Kapalı | Kapalı | 2B | `5.947` | `%57.76` | `%0.0` | `%49.77` | `%121.58` | `+56 sa` / `0.915` | `0.167` |
| **`ABL-1`** | `TV-L1` | **Açık** | Kapalı | Kapalı | 2B | `10.198` | `%67.60` | **`%100.0`** | `%3.07` | `%121.58` | `+28 sa` / `0.591` | `0.323` |
| **`ABL-2`** | `TV-L1` | **Açık** | **Açık** | Kapalı | 2B | **`0.530`** | **`%4.86`** | **`%100.0`** | **`%1.61`** | `%121.58` | `+28 sa` / `0.591` | `0.402` |
| **`ABL-3`** | `TV-L1` | **Açık** | **Açık** | **Açık** | 2B | **`0.530`** | **`%4.39`** | **`%100.0`** | **`%1.85`** | `%121.58` | `+28 sa` / `0.591` | `0.783` |
| **`ABL-4 (Tam 4B)`** | **`TV-L1 + 4B`** | **Açık** | **Açık** | **Açık** | **4B** | **`0.530`** | **`%4.39`** | **`%100.0`** | **`%1.85`** | **`%1.08`** | **`+56 sa` / `0.951`** | **`0.771`** |
| **`ABL-4-DIS`** | **`R03 DIS + 4B`** | **Açık** | **Açık** | **Açık** | **4B** | **`0.223`** | **`%3.57`** | **`%100.0`** | `%25.48` | **`%1.08`** | **`+56 sa` / `0.951`** | **`0.316`** |

![Tablo 6.2 Kontrollü Ablation Study Grafiği](gorseller_final/2_tablo62_ablasyon_grafik.png)

#### B. Tam `M01 → M02 → M03` Zinciri Çok-Senaryolu Bileşen Deneyi *(Ahmet Eren Aktaş — `48` Yapay Çift, `6` Senaryo)*

| Deney Satırı | Motor | Toprak M. | Işık D. | Örtüşme M. | Büyüme Hızı Hatası `%` (Ort. / Ortanca) | `F03 ≤ %5` Geçen | Örtüşmede Hatalı Nokta | Süre `p95 [sn]` |
|---|---|---|---|---|---|---|---|---|
| **`EXP-0`** | `Farnebäck` | Kapalı | Kapalı | Kapalı | `29.3 / 29.2` | `0 / 48` | `%100` | `0.02` |
| **`ABL-1`** | `TV-L1` | Açık | Kapalı | Kapalı | `107.2 / 20.1` *(ışıkta `%617`)* | `1 / 48` | `%100` | `8.35` |
| **`ABL-2`** | `TV-L1` | Açık | Açık | Kapalı | `18.7 / 12.5` (`p = 0.001`) | `8 / 48` | `%100` | `8.45` |
| **`ABL-3`** | `TV-L1` | Açık | Açık | Açık | `16.2 / 9.7` (`p = 0.03`) | `8 / 48` | **`%11`** | `13.27` |
| **`TAM` (`ABL-3` + kaba-ince + parlama + `bg_swap`)** | **`TV-L1`** | **Açık** | **Açık** | **Açık** | **`11.4 / 5.6`** *(yerel `main` M03: `13.5 / 4.8`, `25/48`)* | **`22 / 48`** | **`%18`** | **`1.42`** |

Tek bileşen çıkarma testinde en büyük anlamlı katkılar **kaba-ince hizalama (`+4.7 puan`, `p = 0.014`)**, **TV-L1'in Farnebäck'e üstünlüğü (`+2.0 puan`, `p = 0.014`)** ve **toprak takası (`+1.8 puan`, `p = 0.006`)** olarak ölçülmüştür.

### 6.3 Dört Uluslararası Benchmark Grubunda Sıfır-Ayar Genelleme ve `F04` Erken Stres

Hiçbir eşik değiştirilmeden 4 farklı kamera ve bitki türünün ayrılmış `test` bölmelerinde **`0` çökme** ile elde edilen sonuçlar:
- **Aberystwyth (`RGB`):** `3` aktif test saksısında `24 sa` eş-faz büyümesi `+0.0033 .. +0.0058 sa⁻¹`, Green uyumu **`%97.94`**.
- **KOMATSUNA (`4B RGB-D`):** `komatsuna_p01` (`51` adım) 4B büyüme `+0.0143 sa⁻¹`, Green **`%99.35`**, kuraklık erken tespiti **`+56.0 sa` (`F1 = 0.9508`, `0` kontrol yanlış alarmı)**.
- **OPPD & Zenodo `10991581` Mısır (`RGB` & `NGB`, `Δt = 24 sa`, `γ = 0`):** `OPPD` Green **`%98.61`**; gerçek mısır `Trial 001` (`p02` vs `p03`) renk alarmından **`+6 gün (+144.0 sa)`** erken tespit; `Deneme 3` piksel büyümesiyle güvenilir `2–3` çiftinde **`F1 = 1.00`** (`7` aralık toplamında `F1 = 0.86`, `1.00` duyarlılık).
- **ChronoRoot 2.0 (`NIR`):** Aktif `2` test plakasında Green **`%99.10`**; düşük alanlı (`< %0.1`) `rpi7_cam3` `2` adım `M01` fail-safe ile şeffaf atlandı.

### 6.4 Harici (Dağılım-Dışı) Açık Veri Doğrulaması: 2-Fazlı Wageningen NPEC Kinoa & *Fittonia* Canlanması

Projedeki 4 benchmark grubundan bağımsız iki gerçek açık kaynak veri setinde sıfır parametre ayarıyla hem **sağlıklı büyüme → kuruma geçişi** hem de **sulama sonrası turgor canlanması** sınanmıştır (`outputs/external_validation/external_validation_report.json`):
- **2-Fazlı `Pasto` (`p13` Kurak vs `p09` Kontrol, `24` gün, `23 Ara – 15 Oca`):** Faz 1'de (`0..240 sa`) bitki **`+%71.8`** büyümüş (`88.3k → 151.8k px`) ve ilk `10` günde **`0`** alarm üretmiştir. Faz 2'de (`-%16.5` büzülme, kuru doku `%3.51 → %12.75`) **`TV-L1`** `288.0 sa`'te (`3–4 Oca`, yaprak sararması belirginleşmeden önce) kalıcı stres alarmı (`tepe Φ_stres = 3.82`, Green **`%99.45`**) tetiklemiş; kontrol saksısında **`0`** kalıcı yanlış alarm çıkmıştır.
- **2-Fazlı `Bastille` (`p51` Kurak vs `p38` Kontrol, `24` gün):** Faz 1'de **`+%40.0`** büyürken **`0`** kalıcı alarm oluşmuş; Faz 2'de (`-%21.3` büzülme, kuru doku `%2.61 → %11.78`) **`TV-L1`** (`tepe 12.68`, Green **`%99.41`**) ve **`Farnebäck`** (`tepe 14.39`, Green **`%99.59`**) `528.0 sa`'te kalıcı alarm vermiştir. Hiç kurumayan sağlıklı `p38` kontrolü `7.4×` yeşil alan artışı (`27.5k → 202.5k px`) ile **`0`** kalıcı yanlış alarm üretmiştir.
- **Wikimedia Commons *Fittonia albivenis* Sulama Canlanması (`3.5 sa`, `18` adım, `CC BY-SA 3.0`):** Solmuş bitkinin sulama sonrası hızla dikleştiği bu negatif kontrol dizisinde birincil **`TV-L1`** motoru **`0`** yanlış kalıcı alarm (`tepe Φ_stres = 1.28 < 1.65`, `%100 SHA-256`; beyaz mozaik yaprak damarları nedeniyle ortalama Green `%92.76` şeffaf raporlanmıştır) üretirken, polinom **`Farnebäck`** taban çizgisinin hızlı dikleşmede `0.58 sa`'te yanlış alarm (`tepe 1.99`) vermesi elastik `TV-L1` üstünlüğünü harici veride ayrıca kanıtlamıştır.
- Tüm `8/8` harici motor-çift koşusunda `CLI == GUI SHA-256 = %100` sağlanmıştır; `scripts/import_external_plant_data.py` ile herhangi bir ham fotoğraf klasörü veya `.mp4/.ogv/.avi` videosu tek komutla standart `M01` şemasına aktarılabilmektedir.

![Wageningen NPEC Kinoa Harici Kuraklık Doğrulama Paneli](gorseller_final/6_harici_npec_kinoa_kanit.jpg)

---

## 7. Yapılandırılmış Hata Analizi (`Tip-1 .. Tip-4`), Risk Yönetimi (`R01 .. R06`) ve Şeffaf Sınırlar

### 7.1 Dört Sınıflı Kök Neden Hata Analizi (`Tip-1 .. Tip-4`)

| Hata Sınıfı | Kök Neden | Önlemsiz Hata | Uygulanan Çözüm ve Sonrası | Kalan Sınır / Maliyet |
|---|---|---|---|---|
| **Tip-1: Yaprak Örtüşmesi (*Self-Occlusion*)** | Üst yaprağın alt yaprak üzerine kaymasıyla doku kaybolur, sınırda sahte negatif diverjans oluşur | `MAE = %24.77` | `B3` ileri-geri güven haritası (`%82–%89` yakalama) + yoğun örtüşmede `R06` → **`MAE = %4.75`** (`-%80.8`; yoğun `> %40` örtüşmede `TV-L1 + R06`: `%25.11 → %13.80`) | `+%95–105` çift-yönlü akış süresi (`Q01 ≤ 1.80 sn` içinde); çevredeki `~15 px` bantta kalan sahte küçülme ve kaba-ince hizalamanın kapanan maskeyi küçülme sanması (`M02` notu) |
| **Tip-2: Toprakta Yosun / Yeşil Arka Plan** | Nemli toprakta yeşil alg/yosun veya yeşil su borusu `ExG`'ye sızar | Ham `ExG mIoU = 0.8031` | `M01` bağlı bileşen + rozet merkez Öklid kısıtı → **`mIoU = 0.9606`** (`%100` yosun reddi) | `komatsuna_p01` test sol kenar yeşil borusu (`mIoU = 0.9133`) test sızıntısı yapmamak için şeffaf bırakıldı |
| **Tip-3: Hızlı Sirkadiyen Sıçrama (`> 15 px`)** | Büyük yer değiştirme (`33.7 px`) doğrusal akış varsayımını bozar | `EPE = 7.1155 px` (`M02`: `%18.5`) | Kaba-ince piramit + maske afin ön-hizalama → **`EPE = 0.8263 px`** (`-%88.4`; `M02`: `0.2 px / %1.8`) | `F02 ≤ 1.25 px` altında; ancak yoğun örtüşmede maske küçülmesiyle etkileşebilir |
| **Tip-4: Speküler Yaprak Parlaması (`≥ 250`)** | Islak yaprakta `255` doygun LED yansıması uzamsal gradyanı sıfırlar | `EPE = 0.9660 px` | `M01` Telea *inpainting* + `M02` `remove_glare` → **`EPE = 0.6104 px`** (`-%36.8`) | Çok büyük parlama lekelerinde (`> 20 px`) veya yumuşak kenarlı yapay parlamalarda etki sınırlı |

![Tip-1..4 Kök Neden Hata Taksonomisi Görsel Tanı Paneli](gorseller_final/3_tip1_4_hata_taksonomisi.jpg)

### 7.2 Risk Yönetimi (`R01 .. R06`) Uygulama Özeti ve Dürüst Çalışma Sınırları

| Risk | Tetiklenme Durumu ve Devreye Alınan B / C Planı |
|---|---|
| **`R01` (Dokusuz İç & Basamaklama)** | Hafta 2'de kalibresiz `TV-L1` (`%59.4`) basamaklaması yakalandı → `WLS` afin gradyan, Kontur-TPS (`EPE 0.215 px`) ve `C-Planı` Poligonal Green sınır akısı (`≥ %97.9` uyum; `KOMATSUNA`'da sınırdan ölçüm iç diverjanstan üstün) devreye alındı. |
| **`R02` (`15 dk` Alt-Piksel Gürültüsü)** | Hafta 3'te `Aberystwyth` `15 dk` `SNR = 1.98x < 2.0` ile tetiklendi → `ADR-02` çok-adımlı pencere (`k=8` ile `SNR = 13.72x`) uygulandı. |
| **`R03` (`RAFT` / GPU Darboğazı)** | Taşınabilir GPU'suz CPU ortamında `OptionalRAFTM02Engine` durumu şeffaf raporlandı → **B-Planı (`R03 DIS`, `p95 0.571 sn`)** ve **C-Planı (`Çok-Ölçekli TV-L1`, `MAE %1.30`)** başarıyla devreye alındı. |
| **`R04` (Derinlik Eksikliği / `Δt = 24 sa`)** | `ADR-03` arka plan derinlik çıpalaması (`RMSE 1.68 mm`), `24 sa` eş-faz penceresi ve günlük serilerde Nyquist `γ = 0` makro-kinematik + yan sarkma hızı (`v_yan`) uygulandı. |
| **`R05` (Mikro-Kamera Titremesi)** | Saksı arka plan `ECC/ORB` (`-%93.41`, `0.1285 px`) ve mısır üst LED rafı faz korelasyonu uygulandı. |
| **`R06` (Yoğun Örtüşme & Saksı Platosu)** | `> %40` örtüşmede `TV-L1 + R06` B+C planı (`MAE -%45.04`) ve `komatsuna_p03` saksı doygunluğu kurtarması (`F1: 0.0625 → 0.8158`) uygulandı. |

> **Şeffaf Sınırlar ve Gizlenmeyen Olumsuz Bulgular:**
> 1. **Tam Zincir Zor Senaryolar:** `M03` tek başına gerçek akışla `≤ %0.07` hata üretirken, `M01 → M02 → M03` zincirinde gölge (`%23`), parlama ve ağır örtüşme senaryolarında `F03 ≤ %5` henüz her çiftte sağlanmamaktadır (`outputs/m02/bilesen_deneyi/failures.csv` ve `test_m03_accuracy.py` içindeki `1 strict xfail`).
> 2. **Çözünürlük ve Doku Bağımlılığı:** Düşük çözünürlüklü `KOMATSUNA`'da (`190×166 px`) `TV-L1` büyümeyi yaklaşık yarı yarıya eksik ölçerken `Farnebäck (TAM)` üstündür; ayrıca optik akış yalnızca var olan yaprağın genişlemesini ölçer, yeni yaprak açılmasını göremez.
> 3. **Örneklem ve Kadraj Sınırları:** Mısır `Deneme 3` `F1 = 0.86` yalnızca `7` aralıktan hesaplanmıştır ve kuraklık sonrası 2–3 gün sürdüğü için renk alarmı gecikmesi doğrudan ölçülememiştir (`Trial 001` `+6 gün` ve `KOMATSUNA` `+56 sa` kanıtlarıyla desteklenmiştir). `komatsuna_p03` doygun kontrolde `5` yanlış uyarı ve `maize_t01_p04` sağ kadraj taşması gizlenmeden raporlanmıştır.

---

## 8. Nihai Kabul Testi Matrisi (`F01–F05` & `Q01–Q02`), Tekrarlanabilirlik ve Kaynakça

### 8.1 Eşzamanlı Kabul Testi İzlenebilirlik Matrisi (`7/7 GEÇTİ` — Ayrılmış `test`, `seed = 42`)

| Kod | Gereksinim | Hedef Eşik | Ölçülen Doğrulanmış Nihai Sonuç | Durum |
|---|---|---|---|---|
| **`F01`** | Arka Plan İzolasyonu & Işık Normalizasyonu | `mIoU ≥ 0.92`; gama sapması `≤ %5.0` | Birleşik `test mIoU = 0.9306` (`Aberystwyth test: 0.9364`, `KOMATSUNA: 0.9133`); gama sapması **`%0.178`** | **GEÇTİ** |
| **`F02`** | Yoğun Elastik Optik Akış & 4B Sahne Akışı | Saf `EPE ≤ 0.20 px` (`≥ %75` düşüş); Birleşik `≤ 1.25 px` | `TV-L1`: Saf **`0.1424 px`** (`-%94.0`), Birleşik **`0.4725 px`** (`M02` 48-çift: `0.42 px`) \| `R03 DIS`: **`0.0895` / `0.2044 px`** | **GEÇTİ** |
| **`F03`** | Kinematik Diverjans & Poligonal Green | `MAE ≤ %5.0`; Green `≥ %95.0` | `M03` gerçek akış en kötü **`%0.07`**; `T-VER-01`: `TV-L1 %0.45`, `DIS %0.69`; 4-Grup Green: **`%97.94 – %99.37`** | **GEÇTİ** |
| **`F04`** | Sirkadiyen Anomali & Erken Stres Tespiti | Renkten `≥ 24 sa` önce; `F1 ≥ 0.88` | `KOMATSUNA test`: **`+56.0 sa (F1 = 0.9508)`** \| Gerçek Mısır `Trial001`: **`+144.0 sa (+6 gün)`** (`Deneme 3` güvenilir çift `F1 = 1.00`) \| Harici 2-Fazlı Kinoa (`TV-L1`): `Pasto 288 sa`, `Bastille 528 sa` (`0` Faz-1 / kontrol & *Fittonia* alarmı) | **GEÇTİ** |
| **`F05`** | `PC GUI v2` & Deterministik Raporlama | `SHA-256 = %100`; geçiş `p95 ≤ 200 ms` | 3-Motor, 4-Grup, Kinoa & *Fittonia* **`%100 SHA-256`**; Önbellek `0.097 ms`; **Uçtan Uca Tk Çizim: `PIL 20.20 ms` / `PPM P6 27.12 ms`** | **GEÇTİ** |
| **`Q01`** | `1024×1024` HD İşlem Süresi | `p95 ≤ 1.80 sn/çift` | `TV-L1: 1.201 sn`, `Farnebäck: 1.224 sn`, `R03 DIS: 1.246 sn` (`Intel Core i7-13700HX`, Win 11 CPU) | **GEÇTİ** |
| **`Q02`** | Hata Dayanıklılığı (*Robustness*) | `0` çökme; yapılandırılmış hata kodu | `S1–S8` stres **`8/8`**, Sinan `M01` çapraz **`12/12`**, `M02` Q02 **`11/11`**, Ekip duman **`6/6`**, tüm depo **`188 passed, 1 xfailed`** | **GEÇTİ** |

![Nihai F01-Q02 Kabul Matrisi, Uçtan Uca Tkinter Çizim ve 3-Motor Gecikme Özeti](gorseller_final/5_f01_q02_kabul_ve_gecikme.png)

### 8.2 Tek Komutla Yeniden Üretim Rehberi

| İşlem | PowerShell Komutu |
|---|---|
| Tüm otomatik test paketi (`188 passed, 1 xfailed`) | `.\.venv\Scripts\pytest.exe` |
| Giydirilmiş `PC GUI v2` canlı açılış | `.\.venv\Scripts\python.exe scripts/launch_week9_pc_gui.py` |
| Eşzamanlı `F01–Q02` kabul kapısı & `S1–S8` stres | `.\.venv\Scripts\python.exe scripts/evaluate_week9_acceptance_and_stress.py` |
| Tablo 6.2 gerçek doku ablasyonu & `Tip-1..4` hata analizi | `.\.venv\Scripts\python.exe scripts/evaluate_week8_ablation_and_errors.py` |
| `M02` tüm yöntem, bileşen ve `KOMATSUNA` sonuç tabloları | `.\.venv\Scripts\python.exe scripts/m02_sonuc_tablolari.py` |
| Harici Wageningen NPEC Kinoa doğrulaması | `.\.venv\Scripts\python.exe scripts/import_external_plant_data.py --fetch-npec-quinoa` |
| Bu final raporunun PDF sürümünü yeniden derleme | `.\.venv\Scripts\python.exe scripts/build_final_report_pdf.py` |

### 8.3 Kaynakça ve Açık Veri Arşivleri

1. **Bell, J., & Dee, H. M. (2016).** *Aberystwyth Leaf Evaluation Dataset.* Zenodo. `https://doi.org/10.5281/zenodo.168158`
2. **Uchiyama, H., et al. (2017).** *An Easy-to-Setup 3D Phenotyping Platform for KOMATSUNA Dataset.* ICCV Workshop on Computer Vision Problems in Plant Phenotyping (CVPPP).
3. **Madsen, S. L., et al. (2020).** *Open Plant Phenotyping Database (OPPD).* Remote Sensing, 12(8), 1246. `https://doi.org/10.3390/rs12081246` & Zenodo `7501825`.
4. **Banerjee, B. P., et al. (2024).** *NC State Maize Drought Stress Time-Lapse Dataset (NGB Side-View).* Zenodo. `https://doi.org/10.5281/zenodo.10991581`
5. **Gaggion, N., et al. (2024).** *ChronoRoot 2.0: High-Frequency NIR Arabidopsis Multi-Organ Time-Lapse Benchmark.* GigaDB (`10.5524/102804`) & HuggingFace.
6. **van Vlaardingen, M., et al. (2026).** *Image-based Trait Extraction in Chenopodium quinoa under Drought Stress (Wageningen NPEC).* Journal of Experimental Botany. `https://doi.org/10.1093/jxb/erag358` (`CC BY 4.0`).
7. **Eugster, S. A. (Wikimedia Commons).** *Fittonia albivenis Watering & Turgor Recovery Time-Lapse (3.5 h, 1920×1200).* `https://commons.wikimedia.org/wiki/File:Fittonia_watered.ogv` (`CC BY-SA 3.0`).
8. **Zach, C., Pock, T., & Bischof, H. (2007).** *A Duality Based Approach for Realtime TV-L1 Optical Flow.* DAGM Symposium; **Farnebäck, G. (2003).** *Two-Frame Motion Estimation Based on Polynomial Expansion.* SCIA; **Kroeger, T., et al. (2016).** *Fast Optical Flow using Dense Inverse Search (DIS).* ECCV.
