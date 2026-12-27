# Zaman-Atlamalı (Time-Lapse) Görüntü Dizilerinde Elastik Optik Akış ve Kinematik Alan Analizi ile 4B Bitki Büyüme Dinamiği ve Erken Stres Tespiti

**Birleştirilmiş Final Teknik Raporu (10. Hafta Nihai Mühendislik Teslimatı)**

| Proje Künyesi | Detay |
|---|---|
| **Proje Ekibi & Modüller** | **Ahmed Taha Özpınar** (`M01` Veri Hattı/Ön-İşleme, `T-VER-01`, Sistem Entegrasyonu, `PC GUI v2`, Harici OOD Doğrulama), **Ahmet Eren Aktaş** (`M02` Elastik Optik Akış, Yöntem/Bileşen/KOMATSUNA Deneyleri, `T-VER-02` Çapraz Testi), **Sinan Kabak** (`M03` Kinematik Türev & `F04` Mısır Stres Alarmı, `M04` Arayüz Sözleşmesi, `T-ROB-01` Çapraz Testi) |
| **Ders / Kapsam** | Bilgisayar Mühendisliği Bitirme Projesi / Seçmeli Tasarım I — 10 Haftalık Artımlı Mühendislik ve Doğrulama Döngüsü |
| **Referans Donanım & Yazılım** | `13th Gen Intel Core i7-13700HX` (`24` mantıksal çekirdek), `Windows 11`, `Python 3.10+`, `OpenCV-Contrib 5.1`, `NumPy 2.5`, `SciPy 1.18`, `pytest 9.2`, yerleşik `Tkinter` + `stdlib PPM P6` (tam çevrimdışı / GPU'suz çalışabilir) |
| **5-Katmanlı Veri Stratejisi** | 4 Uluslararası Açık Benchmark Grubu (`Aberystwyth RGB`, `KOMATSUNA 4B RGB-D`, `OPPD & Zenodo 10991581 NGB Mısır`, `ChronoRoot 2.0 NIR`) + **5. Kasıtlı Ekstrem Harici OOD Doğrulama** (`Wageningen NPEC Kinoa`, `DOI: 10.1093/jxb/erag358` & `Wikimedia Fittonia albivenis`) + `500` Çift Analitik Sentetik `T-VER-01` |
| **Nihai Doğrulama Durumu** | `F01–F05` & `Q01–Q02` Eşzamanlı Kabul Matrisi: **`7/7 GEÇTİ`** \| Otomatik Test Paketi (`pytest`): **`192 passed, 1 strict xfailed`** (`0` hata) \| `CLI == GUI SHA-256`: **`%100`** |

---

## Yönetici Özeti

Bu rapor, değişken sera/laboratuvar aydınlatması ve yaprakların birbirini kısmen örtmesi (*self-occlusion*) altında, ardışık bitki görüntülerinden piksel düzeyinde gerçek yüzeysel büyüme hızını (diverjans) ve 3B yaprak açısal çöküşünü (turgor kaybını) nicel olarak ölçerek su/kuraklık stresini gözle görülür sararma (kloroz) oluşmadan **en az 24 saat önce** tespit eden 4 modüllü (`M01 → M02 → M03 → M04`) yazılım sisteminin 10 haftalık nihai mühendislik sonuçlarını sunar.

Çalışma boyunca *"yalnızca çalışan demo"* yaklaşımı yerine **karar — kanıt — sorumluluk** üçlüsüne dayalı mühendislik disiplini izlenmiştir: her tasarım kararı `ADR` kayıtlarıyla gerekçelendirilmiş, her modül resmi tensör/hata sözleşmeleriyle yalıtılmış, tüm deneyler veri sızıntısız (`Plant-ID Disjoint Split`) ayrılmış `test` kümelerinde sabit tohum (`seed = 42`) ile yürütülmüş ve olumsuz/sınır bulgular gizlenmeden raporlanmıştır. Ayrıca sistem, proje veri setlerine benzeyen kolay örneklerle yetinilmeyip **kasıtlı olarak ekstrem fotometrik, zamansal, spektral ve ters-fizyolojik koşullarda seçilen iki harici açık veri setinde** (aşırı karanlık ve `B > G` mavimsi *farina* mumlu 24 günlük 2-fazlı *Chenopodium quinoa* ile 3.5 saatte hızla dikleşen beyaz mozaik damarlı *Fittonia albivenis*) **sıfır parametre ayarıyla (*zero-shot*)** sınanarak çalıştığı kanıtlanmıştır.

| Ekip Üyesi | Birincil Modül Sorumluluğu | Çapraz Test / Kod İnceleme Görevi | Temel Nihai Kanıtlar |
|---|---|---|---|
| **Ahmed Taha Özpınar** | **`M01`** (`src/m01/`): 4-modaliteli veri hattı, Plant-ID sızıntısız bölme, ROI, ışık eşitleme, `R05` hizalama + Sistem entegrasyonu, Tablo 6.2 ablasyon, `PC GUI v2`, harici ekstrem OOD doğrulama & veri aktarıcı (`src/verification/`) | Ahmet Eren'in `M02` modülü için merkez-odaklı `T-VER-01` & `T-VER-01-4D` doğrulama testleri (`tests/test_t_ver_01_simulator.py`) | Birleşik `test mIoU = 0.9306` (gama sapması `%0.178`), `ADR-01 -%64.77`, `R05 -%93.41`, `4B MAE %1.08`, `PC GUI v2` `PIL 20.20 ms` / `PPM P6 27.12 ms`, `%100 SHA-256`, `7/7` kabul |
| **Ahmet Eren Aktaş** | **`M02`** (`src/m02/`): Elastik optik akış motorları (`TVL1Engine`, `FarnebackEngine`), yerel kontrast normalizasyonu, parlama giderme, maske afin kaba-ince hizalama, toprak takası (`bg_swap`), ileri-geri güven haritası ve `48` çiftlik bileşen/yöntem + `KOMATSUNA` deneyleri | Sinan'ın `M03` modülü için sayısal doğruluk çapraz testleri (`tests/test_m03_accuracy.py`, `18` test; 2 açık `xfail` ile raporlandı) | Adil karşılaştırma `TV-L1 tam EPE = 0.42 px` (`p = 0.0004`), `TAM` bileşen deneyi ortanca `%5.6`, gerçek `KOMATSUNA` (`295` çift) `Farnebäck tam IoU = 0.923` (`p < 10⁻⁴³`), `Q02` `11` test |
| **Sinan Kabak** | **`M03 & M04`** (`src/m03/`, `src/m04/base.py`): Kinematik diferansiyel operatörler (diverjans, curl, türev-sonrası maskeli yumuşatma, Green teoremi), NC State mısır kuraklık alarmı (`stres.py`) ve `ExperimentReporterBase` sözleşmesi | Ahmed Taha'nın `M01` modülü için karanlık/bozuk/eşik sınır dayanıklılık testleri (`tests/test_m01_capraz_sinan.py`, `12` test) | Maskeli yumuşatma (`PR #11`) ile düzgün olmayan büyümede en kötü hata `%7.9 → %0.07`; Green uyumu `≥ %99`; mısır Deneme 1 `+7 gün`, Deneme 3 piksel `F1 = 1.00` (güvenilir çift) / `0.86` (toplam); `M01` çapraz testi `12/12` |

---

## 1. Mühendislik Probleminin Tanımı, Paydaşlar, Kapsam ve 4B Kinematik Formülasyon

### 1.1 Teknolojiden Bağımsız Çekirdek Problem, Paydaş İş Akışı ve Kapsam Sınırları

> **Teknolojiden Bağımsız Çekirdek Problem:** Değişken sera/laboratuvar aydınlatması ve yaprakların birbirini kısmen örtmesi (*self-occlusion*) altında, ardışık bitki görüntülerinden piksel düzeyinde gerçek yüzeysel büyüme hızını (diverjans) ve yaprak açısal çöküşünü (turgor kaybını) nicel olarak ölçerek, su veya besin stresini yaprakta gözle görülür renk değişimi (kloroz/sararma) oluşmadan **en az 24 saat önce** güvenilir biçimde tespit etmek.

- **Gerçek Paydaşlar ve İyileştirilen İş Akışı:** Bitki ıslah laboratuvarları, tohum Ar-Ge merkezleri ve kontrollü sera üreticileri mevcut süreçte yaprak boyutunu cetvel/kumpasla manuel ölçmekte veya yaprak sararana kadar sulama/besin stresini fark edememektedir. Sistem bu iş akışını tahribatsız (*non-destructive*), sürekli, çevrimdışı çalışabilen ve günler öncesinden nicel alarm üreten otomatik bir görüntü işleme hattına dönüştürür.
- **Mevcut Çözümlerin Kanıtlı Yetersizliği:**
  1. **Gecikmeli Renk İndeksleri (`ExG`, `NDVI`, `CIE L*a*b*`):** Kuraklık başladığında hücre içi turgor basıncı ilk `6–12` saat içinde düşerek büyüme hızını ve sirkadiyen salınım genliğini bozarken, klorofil yıkımı (gözle görülür sararma) genellikle `48–144+` saat sonra ortaya çıkar. Üstelik sağlıklı bitkide gölgede kalan alt yaşlı yaprakların doğal sararması (*senescence*) renk tabanlı sistemlerde yanlış alarm üretir.
  2. **2B İzdüşüm Yanılsaması:** Tek kameradan 2B maske alanı saymak, yaprağın kameraya doğru `15°` dikleşmesini `cos(15°) ≈ 0.966` oranında daralma sanır. Projemizin `T-VER-01-4D` doğrulamasında `10 mm` turgor sarkması ve `12°` eğilmenin 2B ölçümlerde **`%121.68` sahte küçülme hatası** yarattığı kanıtlanmıştır.
  3. **Açıklık Problemi (*Aperture Problem*) ve Parlaklık Sabitliği İhlali:** Homojen yeşil yaprak içlerinde yerel optik akış sıfıra yakın sahte hız üretir; gün içi sera LED/güneş değişimleri ise parlaklık sabitliğini bozarak durağan piksellerde yapay vektörler oluşturur.
- **10 Haftalık Kapsam İçi ve Bilinçli Kapsam Dışı (*Out-of-Scope*) Sınırları:**
  - **Kapsam İçi:** `M01–M04` çekirdek görüntü işleme/kinematik boru hattı, 3 optik akış motorunun adil kıyaslaması (`Farnebäck`, `TV-L1`, `R03 DIS`), 4B RGB-D perspektif/eğim telafisi, çift-modlu erken stres tespiti, iki tamamlayıcı ablasyon çalışması, yapılandırılmış hata analizi, deterministik masaüstü analiz uygulaması (`PC GUI v2` + CLI) ve evrensel harici fotoğraf/video içe aktarıcı.
  - **Bilinçli Kapsam Dışı:** Donanımsal sulama vanası/IoT aktüatör kontrolü, çok-aylık hasat/rekolte tahmini, sıfırdan büyük ölçekli derin segmentasyon/akış ağı eğitimi (GPU bağımlılığı nedeniyle) ve çok-kullanıcılı bulut SaaS barındırma. Tüm mühendislik eforu çevrimdışı doğruluk, matematiksel tutarlılık ve tekrarlanabilirliğe ayrılmıştır.

### 1.2 Gereksinimlerden Kabul Testine Uçtan Uca İzlenebilirlik Tasarımı (`F01–F05`, `Q01–Q02`)

Proje başında belirsiz hedefler yerine ölçülebilir fonksiyonel (`F01–F05`) ve kalite (`Q01–Q02`) gereksinimleri tanımlanmış ve 2. haftadan itibaren modül, ADR ve test kimlikleriyle eşleştirilmiştir:

| Kod | Tür | Gereksinim Özeti | Ölçülebilir Kabul Eşiği | İlgili ADR & Modül | Test ID & Doğrulama Kümesi |
|---|---|---|---|---|---|
| **`F01`** | Fonksiyonel | Çoklu-modalite ROI izolasyonu ve aydınlatma normalizasyonu | Yaprak `mIoU ≥ 0.92`; yapay gama sapması `≤ %5.0` | `ADR-01`, `R05` / `M01` | `T-UNIT-01` / `Aberystwyth`, `KOMATSUNA` ayrılmış `test` GT |
| **`F02`** | Fonksiyonel | Yoğun elastik optik akış ve 4B sahne akışı | Birleşik `EPE ≤ 1.25 px`; saf büyüme `EPE ≤ 0.20 px` (`≥ %75` düşüş) | `ADR-02`, `ADR-03` / `M02` | `T-VER-01` / `500` çift sentetik + gerçek yaprak bükülme |
| **`F03`** | Fonksiyonel | Kinematik büyüme (diverjans), curl ve Green iç tutarlılığı | Bağıl diverjans `MAE ≤ %5.0`; Poligonal Green uyumu `≥ %95.0` | `ADR-04`, `R01` / `M03` | `T-VER-02` / Sentetik küme + 4 uluslararası benchmark `test` |
| **`F04`** | Fonksiyonel | Sirkadiyen anomali ve erken su/kuraklık stresi tespiti | Renk indeksinden `≥ 24 sa` erken tespit; `F1 ≥ 0.88` | `ADR-03`, `R04`, `R06` / `M03` | `T-VAL-01` / `KOMATSUNA 4B`, `OPPD`, `Zenodo 10991581` Mısır, `NPEC Kinoa` |
| **`F05`** | Fonksiyonel | Çevrimdışı masaüstü analiz arayüzü (`PC GUI v2`) ve CLI raporlama | `seed = 42` ile `%100 SHA-256` CLI==GUI eşliği; geçiş `p95 ≤ 200 ms` | `M04` Sözleşmesi | `T-SYS-01` / 3 motor, 4 benchmark grubu ve harici OOD serileri |
| **`Q01`** | Kalite Kısıtı | `1024×1024` HD uçtan uca analiz gecikmesi (`M01+M02+M03`) | Sabit donanımda `p95 ≤ 1.80 sn/çift` (GPU'suz CPU uyumlu) | `R03`, HD `LUT+0.5×` / `M01–M03` | `T-PERF-01` / `Aberystwyth` HD test alt kümesi |
| **`Q02`** | Kalite Kısıtı | Hata dayanıklılığı (*Robustness*) ve negatif girdi güvenliği | Negatif/bozuk girdide `0` çökme; yapılandırılmış `ERR_*` kodu | Fail-Safe / `M01–M04` | `T-ROB-01` / `S1–S8` stres bataryası, `M01` `12` & `M02` `11` sınır testi |

### 1.3 4B Kinematik Alan, Sayısal Türev ve Çift-Modlu Stres Formülasyonu

Ardışık `t` ve `t + Δt` kareleri arasında optik akıştan elde edilen ham piksel yer değiştirmesi `d(x, y) = (Δx, Δy)` `[px]` zaman adımına bölünerek 2B hız alanı `V(x, y) = (u, v) = (Δx/Δt, Δy/Δt)` `[px/saat]` elde edilir. Sabit `(x, y)` koordinatındaki Eulerian fark yerine akışla takip edilen materyal noktanın **Lagrangian eksenel derinlik farkı** `Δz_Lag = Z_{t+1}(x + Δx, y + Δy) − Z_t(x, y)` kullanılır; `Z ≤ 0` sensör delikleri ve `3 px` sınır uçuşan pikselleri (*flying pixels*) elendikten sonra yaprak maskesi üzerinde metrik **RANSAC düzlem uydurma** (`Z(x, y) = a_m x + b_m y + c`, yüzey eğim normali `cos θ = 1 / √(1 + a_m² + b_m²)`) uygulanır:

1. **Perspektif ve Eğim Düzeltmeli Gerçek 4B Büyüme Hızı (`[saat⁻¹]`):**
   `∇ · V_2B = ∂u/∂x + ∂v/∂y`
   `(∇ · V)_gerçek = ∂u/∂x + ∂v/∂y + 2·Δz_Lag / (z_0 · Δt) − Δ(ln cos θ) / Δt`
2. **Açısal Burkulma / Kıvrılma Şiddeti (`Curl`, `[saat⁻¹]`):**
   `|∇ × V|_z = |∂v/∂x − ∂u/∂y|`
3. **Sayısal Kararlılık ve Poligonal B-Spline Green Teoremi (`F03`, `ADR-04`):**
   Uzamsal türevlerde `3×3` Scharr / merkezi fark (`np.gradient`) ardından `M03` tarafında yalnızca yaprak maskesiyle normalize edilen **türev-sonrası maskeli Gauss yumuşatma** (`G*(h·m) / G*(m)`), `M01–M03` köprüsünde ise gradyan ve güven ağırlıklı (`w = ‖∇I‖₂ · C(x, y)`) **WLS Afin Hız Gradyanı** (`u = a_1 x + b_1 y + c_1, v = a_2 x + b_2 y + c_2 ⇒ ∇ · V = a_1 + b_2`) kullanılır. Örtüşmeyen (`C(x, y) = 1`) üst yaprak dış sınırında periyodik kübik B-spline 2-noktalı Gauss-Legendre çizgi integrali ile alan kuadratürü uyumu doğrulanır: `∬_Ω (∇ · V) dA = ∮_∂Ω (u dy − v dx)` (`≥ %95`).
4. **Boyutsuzlaştırılmış 4B Turgor Çöküş ve Sirkadiyen Stres İndeksi (`Denklem 3`):**
   `Φ_stres(t) = −α·Z(∇ · V_24sa) − γ·Z(A_sirk(t)) + β·Z(Δz_Lag / (z_0 · Δt)) + λ·Z(|∇ × V|_z)`
   Burada `Z(X_t) = (X_t − μ_ref) / (σ_ref + ε)` eşzamanlı sağlıklı kontrol grubuna (veya ilk `48–72` saatlik sağlıklı öz-kalibrasyon dönemine) göre boyutsuzlaştırma operatörüdür; `A_sirk(t) = √[(2/K) ∑ (∇ · V_2B(τ) − ∇ · V_24sa(t))²]` 24 saatlik kayan penceredeki trendden arındırılmış RMS sirkadiyen salınım genliğidir. Günlük (`Δt ≥ 12 sa`) örneklemeli veri setlerinde (`OPPD`, `Zenodo 10991581` mısır, `NPEC Kinoa`) **Nyquist örnekleme teoremi** gereği otomatik olarak `γ = 0` makro-kinematik moda geçilir. Gece boşluklu serilerde (`Aberystwyth`) `24` saatlik eş-faz (`I_t → I_{t+24sa}`) çifti sirkadiyen perspektif salınımını analitik olarak sıfırlar.

---

## 2. Veri Stratejisi, Sızıntısız Bölme Protokolü ve Standart Veri Hattı

Proje, veri toplama gecikmesi ve kalibrasyon belirsizliği yaşamadan literatürle doğrudan kıyaslanabilir kanıt üretmek üzere **4 uluslararası açık erişimli benchmark veri grubunu** ve 10. haftada eklenen **5. kasıtlı ekstrem harici (dağılım-dışı) doğrulama grubunu** kullanmıştır:

| Veri Grubu & Kaynak | Modalite, Çözünürlük ve Örnekleme (`Δt`) | Bölme Manifestosu (`dev / val / test`) | Projedeki Rolü ve Özel Uygulama Notu |
|---|---|---|---|
| **1. Aberystwyth Leaf** (`Zenodo 168158`, UK) | `RGB`, `2560×1920` tepsi → `20` × `380×380` ROI; `Δt = 0.25 sa` (gece boşluklu) + `RGBA` GT | `aberystwyth_20pots_split.json` (`12 / 4 / 4` saksı) | `F01` sıfır-ayar çapraz testi, `R05` ECC titreme telafisi, `ADR-01`, `R02` SNR, `24 sa` eş-faz ve Tablo 6.2 ablasyonu |
| **2. KOMATSUNA RGB-D** (`Kyushu Univ.`, Japonya) | `4B RGB-D` (`16-bit mm`, `0.124987 mm/birim`) + örnek GT maske; `Δt = 4.0 sa`, `10` gün (`300` kare) | `komatsuna_5plants_split.json` (`3 / 1 / 1` bitki; `p01` test) | `F01` `dev` kalibrasyonu, `4B` sahne akışı (`ADR-03`), `M02` gerçek veri `295` çift deneyi, `M03` Green vs diverjans ve `F04` kuraklık (`+56 sa`) |
| **3. OPPD & NC State Mısır** (`Zenodo 7501825` & `10991581`) | `OPPD` `RGB` (`100` kare, `1:1` sabit tuval) + NC State `NGB` (`R=NIR, G, B`) yan-görünüm mısır (`Δt = 24.0 sa`, `γ = 0`) | `oppd_unl_sideview_split.json` & `maize_sideview_real_split.json` (`p02/p03` merkez test) | `UNL-CPPD` portalının `HTTP 404` vermesi nedeniyle açık erişimli `Zenodo 10991581` `HTTP-Range` ile bellek içi çekildi; `F04` erken stres (`Trial 001` ve `Deneme 3`) |
| **4. ChronoRoot 2.0** (`CONICET` / HuggingFace) | Tek-kanallı `NIR` (`2464×3280`) arkadan aydınlatmalı agar Petri plakaları (`36` kare) | `chronoroot_cvppp_split.json` (`8 / 2 / 2` dizi; `3` test plakası) | `ExG` bypass ile arkadan aydınlatmalı `NIR` çapraz genelleme (`fg_ratio > 0.45` polarite terslenmesi çözümü) |
| **5. Kasıtlı Ekstrem Harici Doğrulama: Wageningen NPEC Kinoa** (`DOI: 10.1093/jxb/erag358`, `CC BY 4.0`) & **Wikimedia *Fittonia albivenis*** (`CC BY-SA 3.0`) | **Kinoa:** `24` gün (`2022-12-23 .. 2023-01-15`, `Δt = 24 sa`, 3B derinlik yok, karanlık lineer pozlama + `B > G` mavimsi *farina* mum) 2-fazlı büyüme → kuruma + doğal yaşlanan kontrol; ***Fittonia*:** `3.5 sa` (`19` kare, `.ogv` video, beyaz mozaik damarlar) hızlı sulama canlanması | Tamamen proje dışı (*Out-of-Distribution*, sıfır kalibrasyon / *zero-shot*) | Bilerek en zor spektral, fotometrik, seyrek-zamanlı ve ters-fizyolojik koşullarda seçilerek sistemin en uç sınırda bile `0` çökme ve `0` kontrol/canlanma yanlış alarmıyla çalıştığını kanıtlamak (Bölüm 7.4) |

- **Veri Sızıntısı Önleme (`Plant-ID Disjoint Split`, `src/m01/splitter.py`):** Aynı fiziksel bitkinin farklı saatlerdeki veya farklı açılardaki (`0°`/`90°`) kareleri kesinlikle aynı bölmede (`%60 dev / %20 val / %20 test`) tutulur; `verify_no_leakage` ihlal durumunda `ERR_DATA_LEAKAGE` fırlatır. Tüm hiperparametreler yalnızca `dev` kümesinde sabitlenmiştir.
- **Standart Dizin Şeması (`src/m01/schema.py`) ve Yetim Maske (`mask_0006.png`) Kök Neden Düzeltmesi:** Tüm veri setleri `data/processed/{dataset}/{plant_id}/` altında `rgb_XXXX.png`, opsiyonel `depth_XXXX.png` (`16-bit mm`), opsiyonel `mask_XXXX.png` ve `timestamps.csv` biçimine dönüştürülür. 9. hafta kabul koşusunda `Aberystwyth test mIoU` değerinin beklenmedik biçimde `0.8971`'e düşmesi araştırıldığında, `write_standard_plant_sequence` fonksiyonunun eski 7-karelik dönüştürmeden kalan akşam saatli `mask_0006.png` dosyasını silmeden yeni 9-karelik sabah `rgb_0006.png` üzerine yazdığı bulunmuştur. Yazım öncesi eski dosya temizliği ve `test_write_standard_plant_sequence_removes_stale_files` regresyon testi eklendikten sonra `Aberystwyth test mIoU` gerçek değeri olan **`0.9364`**'e dönmüştür.

---

## 3. Modüler Sistem Mimarisi, Resmi Sözleşmeler ve Mimari Karar Kayıtları (`ADR`)

### 3.1 Dört Modüllü Boru Hattı ve Resmi Tensör / Hata Sözleşmeleri

Sistem, tek bir monolitik betik yerine sorumlulukları kesin biçimde ayrılmış 4 bağımsız modülden oluşur. Modüller arası veri aktarımı `src/common/contracts.py` (`@dataclass(slots=True)`) ve `src/common/errors.py` (`PlantKinematicsError` hiyerarşisi) üzerinden yürütülür; hiçbir modül bozuk çıktıyı bir sonraki aşamaya sessizce aktarmaz:

```text
RawFramePair (RGB/RGB-D/NGB/NIR + Δt)  ──►  [Fail-Safe: ERR_INVALID_FRAME | ERR_CORRUPT_INPUT | ERR_RESOLUTION_MISMATCH]
   ▼
M01: Ön-İşleme, 4-Modaliteli ROI, R05 Hizalama & Işık Eşitleme (src/m01/)
   ──► M01Output (norm_img_t/t1 float32[0,1], mask_t/t1 uint8, eroded_mask_t, depth_t/t1_mm, warp_matrix, diagnostics)
   ▼
M02: Elastik Optik Akış & 4B Sahne Akışı Motoru (src/m02/: TVL1Engine | FarnebackEngine | R03DisOpticalFlowEngine)
   ──► M02Output (displacement_px H×W×2, velocity_field H×W×3 [px/sa], confidence_map C∈[0,1], delta_z_lag_mm, cos_theta)
   ▼
M03: Kinematik Türev, Maskeli Yumuşatma, Poligonal Green & Stres Analizi (src/m03/)
   ──► M03Output (divergence_2d, divergence_true, curl_z [sa⁻¹], mean_growth_rate, stress_score, reliable_pixel_ratio, warnings)
   ▼
M04: ExperimentReporterBase, Headless DesktopAnalysisSession & Giydirilmiş PC GUI v2 (src/m04/base.py + week8/9_pc_gui)
   ──► Bit-Bit Özdeş (SHA-256) JSON/CSV/PNG + 2 Sekmeli Tkinter Arayüzü + error_dump.json Güvenlik Duvarı
```

| Sözleşme / Modül | Kritik Alanlar & Değişmezler (*Invariants*) | Yapılandırılmış Fail-Safe Davranışı (`Q02`) |
|---|---|---|
| **`RawFramePair` → `M01`** | `img_t`, `img_t1` aynı şekil ve sonlu (`np.isfinite`), `dt_hours > 0`, `modality ∈ {RGB, RGB-D, NIR}` | `validate_shapes()` boyut farkında `ERR_RESOLUTION_MISMATCH`, `NaN/Inf`/boş tensörde `ERR_CORRUPT_INPUT`; gece (`μ < 15`), LED patlaması (`μ ≥ 248` veya `%85` doygun), `dt > 2× periyot` veya `< %1` yaprak alanında `ERR_INVALID_FRAME` fırlatır |
| **`M01Output` → `M02`** | `norm_img_t/t1 ∈ [0,1]`, `eroded_mask_t` (`2 px` daraltılmış), temizlenmiş `depth_t/t1_mm` (`Z > 0`), `diagnostics` | `M02` kendisine farklı boyut gelirse `ERR_RESOLUTION_MISMATCH`, `NaN/Inf` gelirse `ERR_CORRUPT_INPUT`, düz/siyah karede (`ΔI < 2/255`) çökmeden `confidence_map = 0` döner; toprak piksellerinde akış kesin `0`'dır (`ADR-01`) |
| **`M02Output` → `M03`** | `displacement_px` (`H×W×2`), `velocity_field` (`H×W×3`), `confidence_map ∈ [0,1]`, `delta_z_lag_mm` | Güvenilir piksel oranı `< %50` ise `warnings` listesine `WARN_LOW_CONFIDENCE` eklenir; boş maskede `0` çökme; gece boşlukları grafikte kesikli çizgiyle gösterilip `24 sa` eş-fazdan hesaplanır |
| **`M03Output` → `M04`** | `ExperimentReporterBase.export_report(metrics, output_dir)` + kanonik `build_canonical_metrics_payload()` | `_assert_no_nan_inf` zehirli metrikte `ERR_CORRUPT_INPUT` yakalar; geçersiz klasörde `ERR_INVALID_DIRECTORY` ile UTC zaman damgalı `error_dump.json` yazar ve GUI'de uyarı diyaloğu gösterir |

### 3.2 Mimari Karar Kayıtları (`ADR-01 .. ADR-04`): Seçenekler, Kanıtlar ve Yeniden Değerlendirme Koşulları

| ADR | Bağlam & Değerlendirilen Seçenekler | Seçilen Karar & 10 Hafta Sonu Ölçülen Deneysel Kanıt | Bilinen Sınır & Yeniden Değerlendirme Koşulu |
|---|---|---|---|
| **`ADR-01`** *(Sınır & Toprak İzolasyonu)* | Toprak/saksı ışık değişimi ve yaprak-toprak süreksizliği türev sıçraması ve kenar frenlemesi yaratıyor. **S1:** Akış sonrası maskeleme. **S2:** Çift aşamalı ROI izolasyonu + erozyon. | **Karar: S2.** Akış öncesi `5 px` Gauss geçişli yumuşak toprak nötrleme (`M01`) + toprak takası (`M02 bg_swap`) + akış sonrası `2 px` erozyon. **Kanıt:** `Aberystwyth` sınır diverjans RMSE **`-%64.77`** (`0.3170 → 0.1109`, eşik `≥ %40`); `TVL1Engine` `MAE`: `%8.4 → %0.81`; `bg_swap` zincir hatasını `%11.5 → %6.7` (`p = 0.006`) düşürdü. | Çok ince fide/çim yapraklarında `2 px` erozyon alanı fazla daraltabilir; yaprak genişliği `< 8 px` olan türlerde `1 px` adaptif erozyona dönülür. |
| **`ADR-02`** *(Adaptif Zaman Adımı)* | `15 dk` aralıkta hareket `< 0.2 px` gürültüde eziliyor; `4 sa+` aralıkta doğrusal akış bozuluyor. **S1:** Sabit `(t, t+1)`. **S2:** Adaptif `(t, t+k)` adımı. | **Karar: S2.** Ortalama yer değiştirmeyi `1.0–4.0 px` bandına taşıyan dinamik adım (`select_adaptive_stride_k` & `select_frame_step`). **Kanıt:** `Aberystwyth` `15 dk` (`k=1`) `SNR = 1.98x (< 2.0)` → `k=4` (`1 sa`) `7.09x`, `k=8` (`2 sa`, `1.21 px`) **`13.72x`**. | Hızlı yaprak salınımında veya *Fittonia* gibi hızlı turgor canlanmasında örtüşme artarsa otomatik `k = 1` adımına dönülür. |
| **`ADR-03`** *(4B Derinlik & Eş-Faz)* | Donanımsal derinlik her sette yok; monoküler derinlik kareler arası ölçek kayması yapıyor. **S1:** Yalnızca `KOMATSUNA`. **S2:** RGB-D'de `RANSAC + Δz_Lag`, kaymalı derinlikte arka plan çıpalama + `24 sa` eş-faz. | **Karar: S2.** Durağan saksı/toprakta En Küçük Kareler çıpalaması (`Z* = s·Z + d`) ve gece boşluğunda `I_t → I_{t+24sa}` eş-faz. **Kanıt:** Arka plan derinlik çıpalaması `RMSE`'yi **`243.23 → 1.68 mm`** düşürdü; `T-VER-01-4D` `12°+10 mm` hatası **`%121.68 → %1.08–%1.89`** oldu; `12.38 sa` gece boşluğu aşıldı. | Tamamen örtülü kanopide görünür toprak `< %5` kalırsa monoküler çıpalama güvenilirliği düşer; bu durumda sabit saksı çerçeve referansına geçilir. |
| **`ADR-04`** *(Türev & Basamaklama)* | Sonlu farklar gürültüyü yükseltir; klasik Gauss toprağı kenardan içeri karıştırır; `TV-L1` basamaklama yapar. **S1:** Ham sonlu fark. **S2:** `WLS` afin + türev-sonrası maskeli Gauss + B-spline Green. | **Karar: S2.** `WLS` öz-doğrulama hatası `%0.425` (sentetik) / `%0.817` (gerçek `KOMATSUNA`); Sinan'ın türev-sonrası maskeli yumuşatması (`PR #11`) en kötü hatayı **`%7.9 → %0.07`**'ye indirdi; 4 benchmark grubunda Poligonal Green uyumu **`%97.94 – %99.37`**. | Mozaik beyaz damarlı yapraklarda (*Fittonia*) maske iç alt-konturlara bölünürse Green uyumu hafif düşer (`%92.76`); dış zarf (*convex/closing*) konturu ile iyileştirilebilir. |

---

## 4. Çekirdek Görüntü İşleme ve Kinematik Modül Tasarımları (`M01`, `M02`, `M03`)

### 4.1 `M01`: Çoklu-Modalite Ön-İşleme, ROI Segmentasyonu, Işık Eşitleme ve `R05` Hizalama *(Ahmed Taha Özpınar)*

`src/m01/` (`preprocessing.py`, `tray_cropper.py`, `depth_anchoring.py`, `drought_pipeline.py`, `schema.py`, `splitter.py`) her girdi kare çiftini 8 adımlı deterministik bir boru hattından geçirir:

1. **Giriş Kalite ve Dayanıklılık Kapısı (`Q02`):** Şekil/`NaN`/`Inf` kontrolü, `dt ≤ 0` veya `dt > 2× periyot` reddi, gece karanlığı (`μ < 15.0`) ve LED aşırı pozlama (`μ ≥ 248.0` veya `%85` doygun piksel) reddi, `< %1` bebek fide/boş saksı ayrıştırması (`ERR_INVALID_FRAME`) ve `Laplacian var < 12.0` kamera odak bulanıklığı tanısı (`blur_warning = 1.0`).
2. **Speküler Yaprak Parlaması Onarımı (`Tip-4`):** Islak yapraktaki `R, G, B ≥ 250` doygun yansımalar `_inpaint_specular_highlights` (Telea *inpainting*) ile komşu dokudan doldurulur (`EPE: 0.9660 → 0.6104 px`, `-%36.8`).
3. **Dört Modaliteli ROI Segmentasyonu (`F01`):**
   - `RGB` (`Aberystwyth`, `KOMATSUNA`, `OPPD`, `NPEC Kinoa`, `Fittonia`): `%70 ExG + %30 CIE L*a*b*` yeşillik skoru + Otsu + fiziksel klorofil bekçisi (`G > 1.04R, 1.08B`) + bağlı bileşen/rozet merkez Öklid kısıtı ile `Tip-2` toprak yosunu reddi (**`%100`**, `mIoU: 0.8031 → 0.9606`).
   - `NGB` (`Zenodo 10991581` mısır): `NDVI_NGB = (NIR − B) / (NIR + B) ≥ 0.22`, `min_nir ≥ 42`, üst `%12` LED raf kesimi.
   - `NIR` (`ChronoRoot 2.0`): Arkadan aydınlatmalı agar plakalarında `fg_ratio > 0.45` ters polarite tespiti + yerel arka plan zarfı (`local_bg − blur`) ile şeffaf parlak agar jelinin elenmesi.
   - `4B RGB-D` (`KOMATSUNA`): `Z ≤ 0` delik ve `3 px` sınır *flying-pixel* temizliği + `48 sa` kalibrasyonlu `z_0` (`516.5–531.6 mm`).
4. **Mikro-Kamera Titremesi Telafisi (`R05`) ve Işık Normalizasyonu (`F01` / `Q01`):** Yaprak maskesi genişletilerek dışlandıktan sonra yalnızca hareketsiz saksı/toprakta `ECC` (`ORB+RANSAC` yedekli; mısırda üst LED rafı faz korelasyonu) uygulanarak `1.9503 px` titreme **`0.1285 px`**'e (**`-%93.41`**) bastırılmıştır. Arka plan çıpalı gama/kazanç + sınır-korumalı `LAB Retinex/CLAHE` (`clipLimit = 1.8`) ile gama parlaklık sapması **`%0.178`** (`≤ %5.0`) düzeyinde tutulmuştur. `≥ 768 px` HD karelerde yalnızca yüksek çözünürlük dalına izole edilen `256`-girişli `LUT` + `0.5×` piramit hızlandırmasıyla `< 768 px` sonuçları bit-bit korunurken `Q01` (`≤ 1.80 sn`) sağlanmıştır.

| `F01` Gerçek Benchmark Doğrulaması | Bitki / Kare | Ortalama `mIoU` (`≥ 0.92`) | Gama Sapması (`≤ %5.0`) | Şeffaflık Notu |
|---|---|---|---|---|
| **KOMATSUNA (`DEV / VAL / TEST`)** | `5` bitki / `300` kare | **`0.9223`** (`dev 0.9249`, `val 0.9244`, `test 0.9133`) | **`%0.612`** | `p01` test sol kenar yeşil boru (`Tip-2`) test sızıntısı önlemek için değiştirilmedi |
| **Aberystwyth (`DEV / VAL / TEST`, Sıfır-Ayar)** | `20` saksı / `140` ROI | **`0.9420`** (`dev 0.9419`, `val 0.9507`, **`test 0.9364`**) | **`%0.072`** | `KOMATSUNA dev` eşikleri hiç değiştirilmeden aktarıldı; boş saksılar `0` çökme |
| **Birleşik Nihai `TEST` (`F01` Kabul Kapısı)** | Ayrılmış `test` | **`0.9306`** (**GEÇTİ**) | **`%0.178`** (**GEÇTİ**) | `week9_f01_q02_acceptance_matrix.csv` (`seed = 42`) |

### 4.2 `M02`: Elastik Optik Akış Motorları, Kaba-İnce Hizalama, Toprak Takası ve Güven Haritası *(Ahmet Eren Aktaş)*

`src/m02/` (`engines.py`, `flow.py`, `synth.py`, `procedural.py`, `scenarios.py`, `ablation.py`, `compare.py`) modülü `M01Output → M02Output` sözleşmesini uygular. Projede üç akış algoritması tek ortak arayüz altında kıyaslanmıştır: (1) **Baseline `Farnebäck`** (yerel 2. derece polinom açılımı; çok hızlı ve düşük çözünürlüklü düz yaprakta güçlü, ancak örtüşme kenarlarında sızıntı yapar), (2) **Yöntem A `Dual TV-L1`** (`λ = 0.5`; toplam değişim + L₁ enerji minimizasyonuyla yaprak sınırlarını keskin koruyan elastik akış), ve (3) **Yöntem B / `R03 DIS`** (GPU/PyTorch gerektiren derin `RAFT` modelinin taşınabilir CPU ortamında `Q01` bütçesini aşması üzerine `OptionalRAFTM02Engine` sözleşmesi korunarak devreye alınan piramit tabanlı *Dense Inverse Search* motoru). Önerilen **"TAM"** yapılandırmanın her bileşeni ayarda hiç kullanılmamış test tohumlarında doğrulanmıştır:

| `M02` Bileşeni | Teknik Uygulama | Ölçülen Etki ve Mühendislik Gerekçesi |
|---|---|---|
| **Çekirdek Akış Motorları** | `TVL1Engine` (`λ = 0.5`), `FarnebackEngine` ve CPU yedek `R03DisOpticalFlowEngine` | `TV-L1` kenarları korur; adil karşılaştırmada tam yapılandırmayla `Farnebäck`'ten anlamlı derecede üstün (`EPE 0.42` vs `0.56 px`, `p = 0.0004`) |
| **Yerel Kontrast Normalizasyonu** | `preprocess("norm")` (`σ = 12`) | `TV-L1` parlaklık değişimine çok duyarlı: ışık değişiminde hata **`8.7 → 0.16 px`** |
| **Parlama Giderme (`Tip-4`)** | `remove_glare`: `V ≥ 230` ve `S ≤ 60` pikseller çevresinden doldurulur | Islak yaprak yansımalarında gradyan kaybını önler (Hafta 3 senaryosunda `EPE 1.20 px` vs `Farnebäck 1.77 px`) |
| **Kaba-İnce Ön-Hizalama (`Tip-3`)** | `compute_flow_prealigned`: maskelerden afin `A`, ardından artık akış `F(x) = A(x + r(x)) − x` | Büyük harekette hata **`2.3–3.7 → 0.27 px`** (`EPE 5.2 → 0.2 px`); ayrıca `TV-L1`'i **`~5×` hızlandırır** (`p95: 8.45 → 1.42 sn`) |
| **Toprak Takası (`bg_swap`)** | Hizalanmış `kare2`'nin toprağına `kare1`'in (ışığı uydurulmuş) kendi toprağı konur | Ön-hizalamanın durağan toprağı çekerek kenarda eksik büyüme üretmesini önler: zincir büyüme hatası **`%11.5 → %6.7`** (`p = 0.006`) |
| **İleri-Geri Güven Haritası (`B3`)** | `‖F(x) + B(x + F(x))‖₂ < 0.5 + 0.05·‖F‖`; ikili (`binary`) ve sürekli (`soft`, `0–1`) mod | Üst üste binen yaprakta kapanan noktaların **`%82–%89`**'unu yakalar; güvensiz noktaların hatası `3.5–4×` yüksek; `soft` güven `AUSE`'yi **`0.152 → 0.098`** iyileştirir |
| **Adaptif Kare Aralığı (`ADR-02`)** | `select_frame_step`: yaprak hareketi `1–4 px` olacak adımı seçer | `< 1 px` gürültüye, `> 4 px` doğrusal akış bozulmasına karşı otomatik koruma |

### 4.3 `M03`: Kinematik Diferansiyel Operatörler, Maskeli Yumuşatma ve Erken Su Stresi Alarmı *(Sinan Kabak)*

`src/m03/` (`kinematics.py`, `analyzer.py`, `stres.py`) modülü, akış vektör alanından büyüme hızı (`div`), dönme (`curl`), sınır akısı (`green_check`) ve günlük kuraklık stres alarmı üretir:

1. **Türev-Sonrası Maskeli Gauss Yumuşatma (`PR #11`, `_maskeli_yumusat`):** Ahmet Eren'in `tests/test_m03_accuracy.py` çapraz testinde klasik `σ = 2` Gauss yumuşatmanın yaprak kenarındaki sıfır toprak hareketini içeri karıştırarak düzgün olmayan büyümede `%5.5` ortalama (`%7.9` en kötü — `F03` ihlali) hata ürettiği yakalanmıştır. Önce merkezi fark (`np.gradient`) alıp ardından en dış halka hariç yalnızca yaprak pikselleriyle normalize maskeli yumuşatma (`G*(h·m) / G*(m)`) uygulanarak en kötü hata **`%7.9 → %0.07`**'ye (ortalama **`%0.03`**) düşürülmüştür.
2. **Green Teoremi ve `R01` Sınırdan Ölçüm Kanıtı:** Cevabı bilinen kayma, büyüme (`α ∈ {0.01, 0.025, 0.05}`), dönme ve küçülme alanlarında `green_check` uyumu `≥ %99` çıkmıştır. Yaprağın iç `%75`'i sıfırlandığında (`R01`) içeriden ortanca `0` verirken sınırdan Green doğru büyümeyi korumuştur. Gerçek `KOMATSUNA bitki 1` (`51` çift, `~9` günde `13×` alan) üzerinde elle çizilmiş maske referansına (`1.36 %/sa`) kıyasla **sınırdan Green (`1.26 %/sa`, `%7` fark, `r = 0.72`)**, içeriden diverjanstan (`1.15 %/sa`, `%15` fark, `r = 0.58`) üstün çıkmıştır.
3. **NC State Mısır Kuraklık Alarmı (`src/m03/stres.py`) ve Yüzde → Piksel Keşfi:** `Zenodo 10991581` `NGB` kamerada canlılık `(NIR − B)/(NIR + B)` ve gövdeye bağlı tek-kare ölçümüyle çıkarılmıştır. Susuz bitkinin günlük büyümesi eşzamanlı sulanan kontrolün `(1 − 0.15)` katının altına **üst üste 2 gün** düşerse alarm üretilir:
   - **Deneme 1 (`10` gün, kuraklık 1. gün):** Güvenilir `2–3` çiftinde büyüme alarmı 2. gün çalmış, renk alarmı 10 gün boyunca gelmemiştir (**en az `+7 gün` erken tespit**).
   - **Deneme 3 (`17–22 Aralık 2020`, kuraklık `20 Aralık`):** Başlangıçta `3.` kontrol bitkisi `2.` bitkinin yarısından küçük olduğu (`15.278` vs `36.290 px`) için aynı `~7.000 px` büyüme küçük bitkide `%50`, büyük bitkide `%19` görünerek yüzde yönteminde `19 Aralık` **yanlış alarmına** yol açmıştır. `gunluk_buyume_miktari` (mutlak piksel büyümesi) eklendiğinde kuraklık öncesi oranlar `0.92` ve `0.99`'a düzelmiş, alarm tam `22 Aralık`'ta doğru çalmış ve **güvenilir `2–3` çiftinde `F1 = 1.00`** (`7` aralık toplamında `F1 = 0.86`, duyarlılık `1.00`, renk alarmından önce) elde edilmiştir.

<!-- fig-row-2 -->
![M03 Türev-Sonrası Maskeli Yumuşatma İyileşmesi (PR #11)](gorseller_sinan/3_maskeli_yumusatma.png)
![NC State Mısır Deneme 3 Yüzde vs Piksel F1 Skoru](gorseller_sinan/4_f1.png)

<!-- fig-row-2 -->
![NC State Mısır Deneme 3 Yaprak Alanları](gorseller_sinan/1_deneme3_alan.png)
![Mısır Deneme 3 Yüzde vs Piksel Büyüme Karşılaştırması](gorseller_sinan/2_yuzde_piksel.png)

---

## 5. Uygulama Mimarisi ve Yazılım Mühendisliği Gerçekleştirimi (`M04`: `PC GUI v2`, Headless Çekirdek, CLI ve Veri İçe Aktarıcı)

> **Tasarım İlkesi:** Bu bölüm bir son-kullanıcı kılavuzu değil; `PC GUI v2` masaüstü uygulamasının, headless oturum denetleyicisinin, CLI araçlarının ve harici fotoğraf/video içe aktarıcısının yazılım mimarisini, veri akışını, eşzamanlılık modelini, görselleştirme/stres algoritmalarını, determinizm sözleşmesini ve ölçülen performans/dayanıklılık metriklerini belgeleyen teknik spesifikasyondur.

### 5.1 Çift Katmanlı Uygulama Mimarisi ve Sıfır-Bağımlılıklı Teknoloji Seçimi

Uygulama katmanı, Sinan Kabak'ın `src/m04/base.py` içindeki `ExperimentReporterBase` soyut sözleşmesini somutlayan tek bir headless çekirdek (**`DesktopAnalysisSession`**, `src/verification/week8_pc_gui_session.py`) üzerine iki eşdeğer cephe olarak inşa edilmiştir: (1) giydirilmiş 2 sekmeli etkileşimli masaüstü arayüzü (**`launch_dressed_tkinter_pc_gui_v2`**, `src/verification/week9_pc_gui_and_acceptance.py` & `scripts/launch_week9_pc_gui.py`) ve (2) otomatik toplu deney/CI komut satırı araçları (`launch_week9_pc_gui.py --headless-smoke / --compare-engines`, `run_week5_mvp.py`, `evaluate_week9_acceptance_and_stress.py`, `import_external_plant_data.py`).

- **Neden `Streamlit / PyQt6` Yerine Yerleşik `Tkinter (clam)` + İkili `PPM (P6)` Yedeği Seçildi?**
  - **Tam Çevrimdışı (*Offline*) ve Sıfır Ek Çerçeve Bağımlılığı:** Web sunucusu/tarayıcı portu (`Streamlit`) veya ağır C++ Qt ikilileri (`PyQt6`) gerektirmez; Python standart kütüphanesiyle her Windows savunma bilgisayarında soğuk başlangıç gecikmesi olmadan açılır.
  - **Sıfır-Pillow Geri Dönüş Mimarisi (`rgb_array_to_tk_photoimage`):** Varsayılan arka uç `PIL.ImageTk.PhotoImage` kullanır; ancak `Pillow` paketi kurulu olmayan çıplak bir Python ortamında dahi `P6\n{W} {H}\n255\n` ikili PPM başlığı ile ham `uint8 RGB` baytlarını doğrudan `tk.PhotoImage(data=ppm_bytes, format="PPM")` nesnesine çeviren **`stdlib_PPM_P6`** geri dönüş yolu otomatik devreye girer.

### 5.2 Otomatik 5-Modlu Profil Çözümleyici, 10 Hazır Seri ve Evrensel Fotoğraf/Video İçe Aktarma Hattı

Kullanıcıya karmaşık algoritma/eşik formu dayatmamak için `DesktopAnalysisSession.load_and_run_sequence` içine klasör yapısını (`depth_*.png`, modalite/kamera ipuçları, `timestamps.csv`) çözümleyen **`_resolve_sequence_profile`** ve **`_infer_median_period_from_timestamps_csv`** motorları yerleştirilmiştir. Zaman damgası çıkarıcısı ardışık farklardaki `> 3 × P25` gece/veri kopması boşluklarını ayıkladıktan sonra medyan örnekleme periyodunu (`Δt`) otomatik belirler:

| Otomatik Profil (`profile_label`) | Tetiklenme Koşulu | Otomatik `M01Config` & Çözünürlük Ayarı | Kapsanan Hazır / Harici Seriler |
|---|---|---|---|
| **`RGB (Standart)`** | `depth_*.png` yok, standart RGB | `enable_alignment=True`, `pre_flow_roi_isolation=True`, `Δt = 0.25 sa` (`Aberystwyth`) veya `26 sa` (`OPPD`) | `Aberystwyth · Rozet Yaprak (RGB)`, `OPPD · Sera Kuraklık (RGB)` |
| **`4B RGB-D (Kinect)`** | Klasörde `depth_*.png` var | `modality="RGB-D"`, `Δt = 4.0 sa`, `depth_border_erosion_px=3`, 4B `Δz_Lag + RANSAC cos θ` aktif | `KOMATSUNA · Kuraklık vs Kontrol (4B)` *(eşleşmeli kontrol bağlı)*, `KOMATSUNA · 4B Büyüme (RGB-D)` |
| **`NGB Yan-Görünüm (R=NIR)`** | `maize_t` / `maize_sideview` / `ngb` | `camera_mode="NGB"` (`NDVI_NGB`), `max_period_multiplier=2.2`, `Δt = 24.0 sa`, `m03.stres` alan-büyüme füzyonu | `NC State Mısır · Kuraklık (NGB)` *(eşleşmeli `p03_control` bağlı)* |
| **`ChronoRoot NIR (ExG Bypass)`** | `rpi` / `chronoroot` / `NIR` | `enable_alignment=False`, `min_plant_area_ratio=0.001`, `max_input_dim=656` (`0.20×`), ters polarite `fg_ratio > 0.45` | `ChronoRoot 2.0 · Agar Fide (NIR)` |
| **`Harici RGB (Otomatik Δt)`** | `external` / `quinoa` veya serbest kullanıcı klasörü | `_infer_median_period_from_timestamps_csv` ile otomatik `Δt` (ör. `24 sa` veya `0.194 sa`), `min_plant_area_ratio=0.0004` | `NPEC Kinoa Pasto` & `Bastille` (2-fazlı + eşleşmeli kontrol), `NPEC Sağlıklı Kontrol`, `Fittonia Canlanma (3.5 sa)` ve `Klasör...` özel serileri |

- **Uygulama İçi 10 Hazır Seri ve Evrensel Harici Veri Aktarıcı (`scripts/import_external_plant_data.py`):** Üst araç çubuğundaki `Seri` seçicisi 4 benchmark grubundan **6 hazır seriyi** ve dağılım-dışı doğrulamadan **4 harici seriyi** (toplam **10 hazır seri**) varsa eşleşmeli sağlıklı kontrol diziniyle (`control_plant_dir`) birlikte tek tıkla yükler. `Klasör...` seçicisi diskteki herhangi bir standart bitki klasörünü canlı analiz eder. Ayrıca **`import_external_folder_or_video_to_schema`** (`src/verification/external_validation.py`), ham fotoğraf klasörlerini (`.png/.jpg/.jpeg/.bmp/.tif/.tiff`) veya time-lapse videolarını (`.mp4/.webm/.ogv/.avi/.mov/.mkv`) alıp **EXIF `DateTimeOriginal` (`36867`/`306`)** veya dosya adı zaman damgalarından kronolojik zaman eksenini çıkarır, monotonluk kontrolünden geçirir, en-boy oranını koruyarak `max_dim` sınırına ölçekler, farklı boyutlu kareleri ilk kareye uyarlar ve `--run-check` bayrağıyla `M01–M04` duman testini tamamlayarak doğrudan `PC GUI v2`'ye hazır hale getirir.

### 5.3 Görsel Gösterge Tuvali (`2×2` Kartlar), Çift-Modlu Stres Motoru ve 2 Sekmeli Etkileşim Mimarisi

`PC GUI v2` (`980×760 px`, minimum `840×660 px`) görsel gürültüden arındırılmış minimalist bir mühendislik gösterge paneli olarak tasarlanmıştır:

- **Üst Araç Çubuğu ve 4 Dinamik KPI Kartı:** Araç çubuğu `Seri` seçici, `Klasör...` tarayıcı, `Yöntem` seçici (`TV-L1`, `R03 DIS`, `Farnebäck`), `Analiz Et`, `PNG` (aktif 4-panelli tuvali kaydetme) ve `Rapor` (deterministik JSON/CSV dışa aktarma + `SHA-256` özet diyaloğu) kontrollerini tek satırda toplar. Hemen altındaki 4'lü KPI şeridi canlı olarak **(1) `Ortalama Büyüme`** (`+0.01434 /sa`), **(2) `Stres Durumu`** (yeşil `Normal (Φ ...)` veya kalıcı alarmda kırmızı `ALARM (saat · Φ ...)` dinamik stil geçişli), **(3) `Green Tutarlılığı`** (`%99.4`) ve **(4) `Kare ve Tepki`** (`N kare · X ms` canlı uçtan uca `Tkinter` çizim gecikmesi) metriklerini gösterir.
- **Sekme 1 (`Görünüm` — `_render_dashboard_panel_rgb` `2×2` Gösterge Tuvali):**
  - **`1. Gerçek Görüntü` (Sol Üst):** Hiçbir renk filtresi veya germe uygulanmadan `_letterbox_rgb` ile en-boy oranı `%100` korunmuş gerçek kamera fotoğrafı (`pair.img_t`) ve `Adım k/N · t sa` rozeti.
  - **`2. Yaprak Sınırı ve Hareket` (Sağ Üst):** `%25` yumuşatılmış arka plan üzerinde `M01` ROI konturu (yeşil), Poligonal Green teoreminin hesaplandığı B-spline sınır eğrisi (açık mavi), dinamik kazanç ölçekli lacivert-gölgeli sarı `M02` yer değiştirme okları, `Motor · Güven %...` etiketi ve güvenilir piksel oranı `< %50` olduğunda otomatik beliren kırmızı **`Düşük Güven` (`WARN_LOW_CONFIDENCE`)** şeffaflık rozeti.
  - **`3. Büyüme Haritası` (Sol Alt):** `%68 TURBO` ısı haritası + `%32` gerçek yaprak dokusu harmanı (`+vmax` kırmızı/sarı genişleme, `0.00` yeşil durağan, `-vmax` mavi/lacivert büzülme/sarkma), `%95` persentil dinamik ölçekli dikey renk çubuğu (*colorbar*) ve anlık `Green %...` rozeti.
  - **`4. Büyüme ve Stres Eğrisi` (Sağ Alt):** Sol eksende mavi saatlik büyüme eğrisi (`/sa`), sağ eksende turuncu `Φ_stres(t)` eğrisi, `1.65` kırmızı yatay kesikli alarm eşiği, `≥ 6 sa` gece karanlığı veya veri kopması boşluklarını uydurma veri çizmeden gösteren **gri dikey şerit ve kesikli gri bağlantı çizgisi**, ve aktif adım dikey imleci. Tüm başlık ve eksen etiketleri Türkçe UTF-8 karakterleri (`ç, ğ, ı, İ, ö, ş, ü, Φ`) destekleyen önbellekli `Segoe UI` motoruyla (`_draw_clean_text_rgb`, font yoksa OpenCV ASCII yedeğiyle) çizilir.
  - **Etkileşimli Zaman Çizelgesi:** `◀`, `▶ Oynat / ❚❚ Duraklat` (`350 ms` döngüsel animasyon), `▶`, kaydırıcı (`ttk.Scale`) ve klavye kısayolları (`←`, `→`, `Space`).
- **Sekme 2 (`Karşılaştırma & Kayıtlar`):** Üstte **`3 Akış Motoru Karşılaştırması (seed=42)`** (`compare_multi_engine_on_sequence`: `Motor`, `Geçerli / Atlanan`, `Ort. Büyüme`, `Green`, `Güven`, `Zirve Φ / Alarm`, `Süre [sn]`, `CLI = GUI SHA-256`), altta ise **`Atlanan Kare Kayıtları (M01 / Q02 Şeffaflık)`** tablosu (`Kare Çifti`, `Δt [sa]`, `Hata Kodu`, `Açıklama`) yer alır; elenen hiçbir kare kullanıcıdan gizlenmez.
- **Oturum İçi Çift-Modlu Stres Motoru (`compute_dual_mode_stress_series` & `compute_ngb_sideview_growth_stress`):** Uygulama içinde Denklem 3 tam otomatik yürütülür: `medyan Δt ≥ 12 sa` ise Nyquist gereği `γ = 0` atanır (4B ağırlıkları `(0.65, 0, 0.20, 0.15)`, 2B `(0.65, 0, 0, 0.35)`); yüksek frekanslı 4B'de `(0.40, 0.15, 0.35, 0.10)`, 2B'de `(0.55, 0.30, 0, 0.15)` kullanılır. Eşleşmeli sağlıklı kontrol dizini varsa kayan zaman penceresi (`[t − 28 sa, t + 12 sa]`, günlükte `[t − 3Δt, t + 1.5Δt]`), yoksa ilk `72` saatlik öz-kalibrasyon tabanı uygulanır. `NGB` yan-görünüm mısırda ince yaprakların günlük büyük hareketi nedeniyle düşük kalan optik akış güveni, Sinan Kabak'ın `m03.stres` piksel alan büyümesi kuralıyla (`slow_ratio = 0.15`) adım bazında birleştirilir (`_merge_sideview_stress`). Tek karelik gürültü alarmlarını önlemek için `Φ_stres ≥ 1.65` eşiğinin **ardışık en az 2 adımda** aşılması (`first_sustained_alarm_hour`) şartı aranır.

### 5.4 Asenkron İşçi Mimarisi (`Thread + Queue`), `Tkinter` Çizim Gecikmesi, `%100 SHA-256` Eşliği ve `M04` Fail-Safe

- **Kilitlenmeyen Çoklu İş Parçacığı Mimarisi:** Ağır optik akış ve 3-motor karşılaştırma hesapları arka plan `daemon` iş parçacıklarında (`threading.Thread`) yürütülür. Ana `Tkinter` olay döngüsü `80 ms` aralıklarla `queue.Queue.get_nowait()` üzerinden işçi sonucunu yoklar (`_poll_worker`), geçen süreyi ve belirsiz ilerleme çubuğunu (`Progressbar`) canlı günceller, yarış durumlarını önlemek için işlem boyunca aksiyon butonlarını kilitler ve pencere kapatıldığında (`WM_DELETE_WINDOW` → `_on_close`) bekleyen zamanlayıcıları güvenle iptal eder (`tests/test_external_validation.py` içinde canlı `tk.Tk` ile otomatik test edilir).
- **Uçtan Uca `Tkinter` Çizim Gecikmesi (`F05 ≤ 200 ms`) ve `%100 CLI == GUI SHA-256` Eşliği:** Önbelleğe alınan `2×2` panellerin (`max_cached_steps = 52`) gerçek `tk.Tk()` penceresinde `get_frame_view → PhotoImage → Label.configure → update_idletasks + update` uçtan uca yeniden çizim gecikmesi `40` kare / `80` geçişte ölçülmüş ve tek kanonik serileştirici (`DeterministicMVPReporter`) ile tüm motor ve veri gruplarında bit-bit özdeşlik kanıtlanmıştır:

| `F05` Ölçüm Boyutu (`seed = 42`) | Kapsam / Arka Uç | Ortalama / Değer | **`p95` / Eşlik** | Maksimum / Özet | `F05` Durumu |
|---|---|---|---|---|---|
| **Önbellek Erişimi (`get_frame_view`)** | NumPy `uint8 RGB` RAM önbellek (`40` kare, `80` geçiş) | `0.0746 ms` | **`0.0973 ms`** | `0.1104 ms` | **GEÇTİ** (`~2055×` hızlı) |
| **Uçtan Uca `Tkinter` Çizimi (Varsayılan)** | Gerçek `tk.Tk` + **`PIL.ImageTk`** (`40` kare, `80` geçiş) | `17.71 ms` | **`20.20 ms`** | `20.75 ms` | **GEÇTİ** (`~10×` hızlı) |
| **Uçtan Uca `Tkinter` Çizimi (Pillow'suz)** | Gerçek `tk.Tk` + **`stdlib_PPM_P6`** (`40` kare, `80` geçiş) | `24.96 ms` | **`27.12 ms`** | `40.57 ms` | **GEÇTİ** (`~7.4×` hızlı) |
| **3-Motor `CLI == GUI` (`komatsuna_p01`)** | `Farnebäck` (`6d363148`), `TV-L1` (`ba326441`), `R03 DIS` (`e0c87749`) | `51 / 8` adım, Green `%99.12–99.37` | **`%100 SHA-256`** | JSON & CSV bit-bit özdeş | **GEÇTİ (`3/3`)** |
| **4-Grup Hazır Seri & Harici `CLI == GUI`** | `Aberystwyth`, `KOMATSUNA 4B`, `Mısır NGB`, `OPPD`, `ChronoRoot`, `Kinoa`, `Fittonia` | `5` benchmark + `8` harici koşu | **`%100 SHA-256`** | `0` fark, `0` çökme | **GEÇTİ (`13/13`)** |

- **`M04` Fail-Safe Güvenlik Duvarı:** Geçersiz klasör (`ERR_INVALID_DIRECTORY`), bozuk dosya (`ERR_CORRUPT_INPUT`), çözünürlük uyuşmazlığı (`ERR_RESOLUTION_MISMATCH`) veya metrik yükünde `NaN / ±Inf` (`_assert_no_nan_inf`) yakalandığında uygulama çökmez; UTC zaman damgalı **`GUIErrorDumpRecord` (`error_dump.json`)** dosyasını kaydeder ve kullanıcıya hata kodu ile döküm yolunu gösteren uyarı diyaloğu (`messagebox.showwarning`) açar. Tüm kare çiftleri `M01` kapısında elense dahi ekran çökmez ve kullanıcıyı `Karşılaştırma & Kayıtlar` sekmesine yönlendirir.

![PC GUI v2 Giydirilmiş 4-Panel Arayüzü (KOMATSUNA 4B Kuraklık — Gerçek Görüntü, B-Spline Kontur/Akış, 4B Diverjans ve Φ_stres Alarmı)](gorseller_final/4_pc_gui_v2_arayuz.png)

---

## 6. Doğrulama (`Verification`), Geçerleme (`Validation`), 5 Test Düzeyi ve Dayanıklılık (`Q02`)

### 6.1 Matematiksel Doğrulama (`Verification`) vs. Gerçek Kullanım Geçerlemesi (`Validation`)

- **Verification (`T-VER-01`, `T-VER-01-4D` & Poligonal Green):** Gerçek yapraklarda piksel bazlı yer gerçeği hızı elle etiketlenemediği için, yaprak kütle merkezi `x_c` etrafında `x' = x_c + (1 + α)(x − x_c)` (analitik `∇ · V = 2α ∈ {0.02, 0.05, 0.10}`) uygulayan `500` çiftlik simülatörle (`src/verification/synthetic_simulator.py`) `WLS` öz-doğrulaması `%0.425` (sentetik) ve `%0.817` (gerçek `KOMATSUNA`) hatayla geçilmiştir. `T-VER-01-4D` 3B perspektif/eğim senaryolarında (`src/verification/scene_flow_4d.py`):
  - Saf `14 mm` sarkma + `%5` büyüme: ham 2B hata **`%107.60`** → 4B (`Δz_Lag + RANSAC cos θ`) **`%1.40`**,
  - Saf `15°` eğilme + `%5` büyüme: ham 2B hata **`%70.09`** → 4B **`%1.53`**,
  - Birleşik `10 mm` sarkma + `12°` eğilme + `%5` büyüme: ham 2B hata **`%121.68`** → 4B **`%1.08–%1.89`**.
  Gerçek serilerde periyodik kübik B-spline Poligonal Green sınır akısı uyumu **`%97.94 – %99.37`** (`≥ %95`) ölçülmüştür.
- **Validation (`T-VAL-01`):** `KOMATSUNA 4B` (`test`: **`+56.0 sa, F1 = 0.9508`**; `val`: `+104.0 sa, F1 = 0.9667`; `0` kontrol yanlış alarmı), gerçek `Zenodo 10991581` mısır (`Trial 001` **`+6 gün / +144.0 sa`**; `Deneme 3` piksel `F1 = 1.00 / 0.86`) ve dağılım-dışı ekstrem **Wageningen NPEC Kinoa** (`Pasto 288 sa`, `Bastille 528 sa`, `0` kontrol yanlış alarmı) serilerinde erken uyarı geçerlenmiştir.

<!-- fig-row-2 -->
![Gerçek KOMATSUNA ve Aberystwyth Üzerinde B-Spline Poligonal Green Doğrulaması](gorseller_final/1_mvp_green_dogrulama.png)
![KOMATSUNA 4B +56 sa Erken Stres Penceresi ve Yan-Görünüm Sarkma Doğrulaması](gorseller_final/8_komatsuna_f04_erken_tespit.png)

### 6.2 Beş Test Düzeyi, Üçlü Çapraz Test Matrisi ve `S1–S8` Stres Bataryası (`192 passed, 1 xfailed`)

Rapor Bölüm 5.3'teki **5 test düzeyi** eksiksiz uygulanmıştır: **(01) Birim Testleri** (`test_m01_pipeline.py`, `test_m02_flow.py`, `test_m03_kinematics.py`, `test_m03_green.py`, `test_m03_stres.py`), **(02) Entegrasyon Testleri** (ekip `M01 → M02 → M03 → M04` `6/6` sözleşme duman testi ve `RGB-D` boyut uyarlama), **(03) Sistem Testleri** (`test_week5_mvp_pipeline.py`–`test_week9_gui_and_acceptance.py`, `test_external_validation.py`), **(04) Dayanıklılık Testleri** (`S1–S8` + `M01`/`M02` sınır testleri) ve **(05) Kabul Testi** (ayrılmış `test` bölmelerinde eşzamanlı `F01–Q02` kapısı):

| Çapraz / Dayanıklılık Test Paketi | Yazan → Sınanan | Kapsam ve Negatif / Sınır Senaryoları | Sonuç ve Kapatılan Açıklar |
|---|---|---|---|
| **`tests/test_t_ver_01_simulator.py`** (`8` test) & `evaluate_m02_verification.py` | Ahmed Taha → Ahmet Eren (`M02`) | `500` çiftlik sentetik büyüme/eğilme, `4B` sarkma, `R01` merkez/kenar oranı, `M01 → M02` sözleşmesi | **Geçti (`8/8`)** — `ADR-01` yumuşak toprak nötrleme ile `TVL1Engine` hatası `%8.4 → %0.81` indirildi |
| **`tests/test_m03_accuracy.py`** (`18` test) | Ahmet Eren → Sinan (`M03`) | Düzgün ve düzgün olmayan büyüme, `M01 → M02 → M03` zincir doğruluğu | **`17 passed, 1 strict xfailed`** — Kenar açığı Sinan'ın `PR #11` maskeli yumuşatmasıyla (`%7.9 → %0.07`) kapandı; zincir `M02` açığı şeffaf `xfail` |
| **`tests/test_m01_capraz_sinan.py`** (`12` test) | Sinan → Ahmed Taha (`M01`) | İkinci karanlık kare, eşik altı (`~13`) ve üstü (`~20`), `Inf`, boş kare, boyut farkı, bembeyaz kare, `dt ≤ 0`, yarım JPEG, yanlış uzantı | **Geçti (`12/12`)** — `0` çökme, tüm hata kodları doğru, açık bulunmadı |
| **`tests/test_m02_week10.py`** (`11` test) | Ahmet Eren (`M02` `Q02`) | Boyut uyuşmazlığı (`ERR_RESOLUTION_MISMATCH`), `NaN/Inf` (`ERR_CORRUPT_INPUT`), siyah/düz kare (`güven=0` + `WARN_LOW_CONFIDENCE`), boş/1-px maske, gri kare | **Geçti (`11/11`)** — Anlamsız kare sessizce "hareket yok" diye geçirilmiyor |
| **Ekip Sözleşme Dumanı & Tüm Depo** | Tüm Ekip (`23` test dosyası) | `M01–M04` `6/6` canlı sözleşme + Hafta 5–9 + Harici Doğrulama (`test_external_validation.py`, arka plan `Tk` işçi testi dahil) | **`192 passed, 1 xfailed`** (`0` hata, `0` çökme) |

| Stres Kodu | Saldırgan / Beklenmedik Girdi Senaryosu (`S1–S8`) | Doğrulanan Fail-Safe Davranışı (`0` Çökme) | Ölçülen Sonuç |
|---|---|---|---|
| **`S1`** | `timestamps.csv` eksik / geçersiz klasör | `ERR_INVALID_DIRECTORY` + `error_dump.json` + GUI uyarı diyaloğu | `0` adım, döküm yazıldı (**GEÇTİ**) |
| **`S2`** | Dizi ortasında `0`-bayt ve rastgele bozuk PNG | `run_m01_timeseries(isolate_corrupt_frames=True)` ile `ERR_CORRUPT_INPUT` yalıtımı | `1` sağlam adım korundu, `4` bozuk çift atlandı (**GEÇTİ**) |
| **`S3`** | Gece karanlık (`I = 3`) + LED aşırı pozlama (`254`) | `ERR_INVALID_FRAME` ile her iki uç ışık hatasını reddetme | `4` hatalı adım şeffaf atlandı (**GEÇTİ**) |
| **`S4`** | Karışık zaman damgası + `6.25 sa` veri kopması | Kronolojik sıralama + gece boşluğu işareti + `24 sa` eş-faz kurtarma | `3` geçerli adım, `2` adet `24 sa` eş-faz çifti (**GEÇTİ**) |
| **`S5`** | Dizi ortasında farklı çözünürlük (`212×190` vs `160×160`) | `ERR_RESOLUTION_MISMATCH` ile yalıtıp diziyi kesmeden sürdürme | `2` geçerli adım korundu, `2` uyumsuz atlandı (**GEÇTİ**) |
| **`S6`** | Kare olmayan `RGB-D` (`200×240`) + yarı boyut derinlik & `Z=0` delikleri | `INTER_NEAREST` derinlik örnekleme + `ADR-03` delik onarımı | `3` geçerli 4B adım, `0` hata (**GEÇTİ**) |
| **`S7`** | Kamera odak kayması (`σ = 6.5` blur) + toprak yosunu | `Tip-2` CC yosun reddi + `Laplacian var < 12.0` tanı bayrağı | `moss_rejected=True`, `Laplacian var = 1.072`, `blur_warning=1` (**GEÇTİ**) |
| **`S8`** | `NaN / +Inf` zehirli tensör & metrik yükü (`M01` + `M04`) | `ERR_CORRUPT_INPUT` güvenlik duvarı + `error_dump.json` | Hem `M01` hem `M04` yakaladı (**GEÇTİ**) |

---

## 7. Kapsamlı Deneysel Değerlendirme, Ablation Study ve Kasıtlı Ekstrem Koşullarda Harici Doğrulama

### 7.1 Üç Veri Rejiminde Adil Yöntem Karşılaştırması ve Veri Bağımlılığı Sentezi

Tüm motorlar aynı donanım, sabit tohum (`seed = 42`), ayarda kullanılmamış test kümeleri ve eşleştirilmiş istatistiksel testler (`Wilcoxon + Holm`, `%95 Bootstrap GA`) üzerinde her bileşen tüm yöntemlere ayrı ayrı verilerek kıyaslanmıştır:

| Deney Ortamı ve Veri Kümesi | `Farnebäck` (Ham → Tam) | `TV-L1` (Ham → Tam / Yöntem A) | `R03 DIS` / `C-Planı` (Yöntem B) | Temel Mühendislik Bulgusu |
|---|---|---|---|---|
| **Ahmet Eren — `48` Prosedürel Çift (`1` iş parçacığı, Hafta 6)** | `EPE: 0.90 → 0.56 px` (`p95 0.07 sn`) | **`EPE: 2.19 → 0.42 px`** (`p95 1.14 / 1.21 sn`, `p = 0.0004`) | — | `TV-L1` tek başına zayıf; bileşenlerle `Farnebäck`'ten anlamlı üstün; bulut ve yerel PC'de 3 basamağa kadar aynı |
| **Ahmed Taha — Ayrılmış `Aberystwyth test` (`21` gerçek rozet, `380×380`, Hafta 6–7)** | Saf `0.754 px`, `MAE %21.55` (Ham); Tam `0.511 px`, `MAE %3.95`; `R06` örtüşmede `+%38.7` bozulma | **`Saf EPE 0.177 px`**, **`MAE %2.02`**, `p95 1.356 sn`; `R06` yoğun örtüşmede **`-%45.04`** iyileşme (`%25.11 → %13.80`) | **`DIS: 0.098 px, MAE %1.72, p95 0.571 sn`** \| `C-Planı λ=0.35: MAE %1.30`; `R06` örtüşmede `+%88.7` bozulma | Yüksek çözünürlüklü dokulu yaprakta `TV-L1` ve `R03 DIS` üstün (`DIS` `2.37×` hızlı); yoğun `> %40` örtüşmede **`TV-L1 + R06` tek güvenilir motor** |
| **Ahmet Eren — Gerçek `KOMATSUNA` (`5` bitki, `295` çift, `190×166 px`, Hafta 9)** | **Maske taşıma `IoU: 0.923`**, **`r = 0.85`**, toplam büyüme **`3.33`** (gerçek `3.61`), `p95 0.25 sn` | Maske taşıma `IoU: 0.880`, `r = 0.52`, toplam büyüme `1.90` (`48/295` sıfır akıştan kötü) | `Green %99.37`, `Güven %74.0` | **Kritik Sentez:** Düşük çözünürlüklü, az desenli yapraklarda `Farnebäck (TAM)` üstün (`Wilcoxon p < 10⁻⁴³`). Tek evrensel en iyi motor yoktur; `PC GUI v2` üç motoru da tek tıkla sunar |

### 7.2 İki Tamamlayıcı Ablation Study (Rapor Tablo 6.2)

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

Tek bileşen çıkarma testinde en büyük anlamlı katkılar **kaba-ince hizalama (`+4.7 puan`, `p = 0.014`)**, **`TV-L1`'in `Farnebäck`'e üstünlüğü (`+2.0 puan`, `p = 0.014`)** ve **toprak takası (`+1.8 puan`, `p = 0.006`)** olarak ölçülmüştür.

### 7.3 Dört Uluslararası Benchmark Grubunda Sıfır-Ayar Çapraz Genelleme (`test` Bölmeleri)

Hiçbir eşik değiştirilmeden 4 farklı kamera ve bitki türünün ayrılmış `test` bölmelerinde **`0` çökme** ile elde edilen sonuçlar:

| Benchmark Grubu | Modalite & Örnekleme | Ayrılmış `TEST` Kapsamı | Kinematik / Erken Stres Çıktısı | Poligonal Green (`≥ %95`) | Çökme |
|---|---|---|---|---|---|
| **1. Aberystwyth Leaf** | `RGB` (`Δt = 0.25 sa` + `24 sa` eş-faz) | `3` aktif test saksısı (`pot_09, 11, 12`) | `24 sa` eş-faz büyümesi: `+0.0033 .. +0.0058 sa⁻¹` | **`%97.94`** | **`0`** |
| **2. KOMATSUNA RGB-D** | `4B RGB-D` (`Δt = 4.0 sa`) | `komatsuna_p01` (`51` adım) | 4B büyüme `+0.0143 sa⁻¹`; **`F04 = +56.0 sa (F1 = 0.9508)`** | **`%99.35`** | **`0`** |
| **3. OPPD & Zenodo `10991581` Mısır** | `RGB` & `NGB` Yan-Görünüm (`Δt = 24 sa`, `γ = 0`) | `2` `OPPD` + `p02_drought` vs `p03_control` | Gerçek mısır `Trial 001`: **`+6 gün (+144.0 sa)`**; `Deneme 3`: `F1 = 1.00 / 0.86` | **`%98.61`** | **`0`** |
| **4. ChronoRoot 2.0** | Tek-kanallı `NIR` (agar plakası) | `3` test plakası (`rpi15_cam2`, `rpi7_cam1/3`) | Aktif `2` plaka işlendi; `rpi7_cam3` (`< %0.1` alan) `M01` fail-safe atlandı | **`%99.10`** | **`0`** |

### 7.4 Kasıtlı Ekstrem Koşullarda Seçilen Harici (Dağılım-Dışı) Veri Setleriyle Sıfır-Ayar Stres Doğrulaması

> **Neden Harici Veri Setleri Bilerek Ekstrem Koşullarda Seçildi?** Bir bilgisayarlı görü sisteminin gerçek dünyadaki dayanıklılığı, eğitim/kalibrasyon kümesine benzeyen temiz ve ideal sera rozetlerini tekrar ederek değil; **algoritmanın temel kabullerini (yeşil klorofil baskınlığı, yüksek örnekleme frekansı, 3B derinlik varlığı, homojen büyüme fazı ve tek yönlü sarkma) aynı anda zorlayan uç (ekstrem) dağılım-dışı (*Out-of-Distribution*) koşullarda sıfır parametre ayarıyla (*true zero-shot*)** sınanarak kanıtlanır. Bu amaçla 10. haftada iki bağımsız açık veri seti **bilinçli olarak en zorlayıcı rejimlerinden** seçilmiştir (`outputs/external_validation/external_validation_report.json`):

1. **Ekstrem Koşul 1 — Aşırı Karanlık Lineer Pozlama ve `B > G` Mavimsi *Farina* Mum Tabakası (`Wageningen NPEC Kinoa`, `DOI: 10.1093/jxb/erag358`):** Ham laboratuvar çekimleri hem çok düşük pozlamalıdır (siyah `[0, 0, 0]` arka plan + gece eşiğine yakın karanlık tonlar) hem de *Chenopodium quinoa* yapraklarındaki doğal mavimsi-gri tuz/mum kristalleri (*epicuticular farina*) nedeniyle kanopinin ortalama rengi **`RGB ≈ [45.8, 48.4, 49.5]`** — yani **Mavi kanal Yeşil kanaldan büyük (`B = 49.5 > G = 48.4`)** — çıkmaktadır! Dış veriye bakıp hiçbir eşik gevşetmesi veya kural hilesi yapılmamış; `M01` klorofil bekçisi (`G > 1.08 B`, `ExG ≥ 14`) belirsiz gri-mavi üst dokuyu eleyip yalnızca kesin klorofilli alt/orta yaprak alt kümesini (`Pasto`'da `%3.9`, `Bastille`'de `%18.8`) izole etmiştir. Sistem, **bu aşırı kısıtlı görünür yaprak alt kümesinden bile** `TV-L1` ile **`%99.41 – %99.45` Poligonal Green tutarlılığı** ve doğru kuraklık alarmı üretmiştir!
2. **Ekstrem Koşul 2 — 24 Günlük Çift-Fazlı Rejim Geçişi (Önce `+%40 .. +%72` Gür Büyüme, Sonra `-%16.5 .. -%21.3` Kuruma) + Sağlıklı Kontrolde Doğal Alt-Yaprak Sararması (*Senescence*):** Kolay bir testte bitki ilk günden itibaren solmaktadır. Oysa seçtiğimiz `24` günlük (`23 Ara 2022 – 15 Oca 2023`, ekim sonrası `37.–60.` günler, çiçek/salkım çıkarma evresi) çift-fazlı pencerede bitki Faz 1'de (`0–240 sa`) hızla büyür (`Pasto POT13`: **`+%71.8`**, `88.3k → 151.8k px`; `Bastille POT51`: **`+%40.0`**, `118.5k → 165.8k px`) ve Faz 1 boyunca **`0` kalıcı yanlış alarm** oluşur. Faz 2'de (`264–552 sa`) turgor çöküp büzülme başladığında (`Pasto -%16.5`, kuru doku `%3.51 → %12.75`; `Bastille -%21.3`, `%2.61 → %11.78`), **`TV-L1`** `Pasto`'da **`288.0 sa`**'te (`3–4 Ocak`, yoğun üst yaprak sararmasından **~8–10 gün önce**, `tepe Φ_stres = 3.82`), `Bastille`'de **`528.0 sa`**'te (`tepe Φ_stres = 12.68`) kalıcı alarm tetiklemiştir. Kritik olarak, her gün sulanan sağlıklı kontrol bitkilerinde bile (`POT09`, `POT38`, `7.4×` yeşil kanopi büyümesi) gölgede kalan en alt yaşlı yapraklar doğal olarak sararmaktadır (`POT09` kuru doku `%2.5 → %10.0`). Renk eşikleme yaklaşımları bu doğal yaşlanmada yanlış kuraklık alarmı verirken, kinematik sistemimiz üst kanopinin pozitif genişlemesini ölçerek **sağlıklı kontrollerde 24 gün boyunca `0` kalıcı yanlış alarm** vermiştir!
3. **Ekstrem Koşul 3 — `96×` Seyrek Örnekleme (`Δt = 24 sa`), 3B Derinlik Yokluğu ve Günlük Ağır Örtüşme:** Kinect derinlik sensörü olmadan `Aberystwyth`'ten `96×` daha seyrek günlük karelerde uygulama otomatik olarak `Δt = 24 sa` çıkarıp Nyquist `γ = 0` makro-kinematik moda geçmiş; `Pasto`'daki `3` düşük alanlı adımı çökmeden yalıtıp tüm seriyi `%98.96 – %99.59` Green uyumuyla tamamlamıştır.
4. **Ekstrem Koşul 4 — Ters-Fizyoloji (Negatif Kontrol) ve Keskin Beyaz Mozaik Damar Sınavı (*Fittonia albivenis*, Wikimedia `CC BY-SA 3.0`, `3.5 sa`, `.ogv` Video):** Sistemin *"her büyük yaprak hareketini stres sanıp sanmadığını"* en ağır koşulda sınamak için, tamamen bayılmış *Fittonia* bitkisinin sulama sonrası yalnızca **`3.5 saatte`** (`19` kare, `Δt ≈ 11.7 dk`, `1920×1200` sıkıştırılmış Ogg Theora videosu) hızla ayağa kalkıp dikleştiği (büyük yer değiştirme + perspektif daralması!) ve üstelik yaprak yüzeylerinin keskin **beyaz ağ/mozaik damarlarla parçalandığı** ekstrem bir ters-fizyoloji videosu seçilmiştir. Beyaz damarlar erken karelerde iç alt-kontur bölünmesi yaratsa da (ortalama Green `%92.76`, orta karelerde `%99.5` şeffaf raporlandı), **birincil elastik `TV-L1` motoru bu devasa dikleşme hareketini kuraklık sanmamış (`tepe Φ_stres = 1.28 < 1.65`, `0` yanlış kalıcı alarm)**; buna karşın klasik polinom **`Farnebäck` taban çizgisi `0.58 sa`'te yanlış stres alarmı (`tepe Φ_stres = 1.99`)** üretmiştir! Bu ekstrem negatif kontrol, elastik `TV-L1`'in üstünlüğünü dağılım-dışı gerçek veride doğrudan ispatlamıştır.
5. **Ekstrem Koşul 5 — Çoklu Format (`PNG` & `.ogv`) ve `%100` Determinizm:** Tüm **`8/8`** harici motor-seri koşusunda CLI ile `PC GUI v2` arasında **`%100` bit-bit `SHA-256` özdeşliği** ve `0` çökme sağlanmıştır.

| Harici Ekstrem Seri | Kasıtlı Ekstrem Zorluklar (Sıfır Ayar) | Motor | Geçerli / Atlanan | Green Uyumu | Tepe `Φ_stres` | İlk Kalıcı Alarm (`≥ 1.65`) | Kontrol / Canlanma Yanlış Alarmı | `CLI == GUI SHA-256` |
|---|---|---|---|---|---|---|---|---|
| **Pasto 2-Fazlı** (`POT13` vs `POT09`, `24` gün) | Karanlık + `B > G` *farina* + `Δt=24sa` 2B + Faz 1 `+%71.8` → Faz 2 `-%16.5` + yaşlı alt yaprak | **`TV-L1`** | `20 / 3` | **`%99.45`** | **`3.82`** | **`288.0 sa`** *(sararma öncesi)* | **`0`** *(Faz 1 & `POT09`)* | **`%100`** (`84a2171f`) |
| **Pasto 2-Fazlı** (`POT13` vs `POT09`) | aynı ekstrem 2-fazlı koşullar | `R03 DIS` / `Farnebäck` | `20 / 3` | `%99.08` / `%98.96` | `2.69` / `3.30` | Tekil zirve *(N=2 altı)* | **`0`** | **`%100`** (`dfbd725d` / `4dcb652f`) |
| **Bastille 2-Fazlı** (`POT51` vs `POT38`, `24` gün) | Karanlık + `B > G` *farina* + `Δt=24sa` 2B + Faz 1 `+%40.0` → Faz 2 `-%21.3`; kontrol `7.4×` | **`TV-L1`** | `23 / 0` | **`%99.41`** | **`12.68`** | **`528.0 sa`** *(22. gün)* | **`0`** *(Faz 1 & `POT38`)* | **`%100`** (`4f303ddc`) |
| **Bastille 2-Fazlı** (`POT51` vs `POT38`) | aynı ekstrem 2-fazlı koşullar | `Farnebäck` / `R03 DIS` | `23 / 0` | **`%99.59`** / `%99.44` | `14.39` / `5.15` | **`528.0 sa`** / Tekil zirve | **`0`** | **`%100`** (`6aa729d7` / `29d83e3f`) |
| ***Fittonia albivenis*** (Wikimedia, `3.5 sa`, `.ogv`) | Ters fizyoloji (hızlı dikleşme) + keskin beyaz mozaik ağ damarlar + sıkıştırılmış video | **`TV-L1`** / `Farnebäck` | `18 / 0` | `%92.76`* / `%96.28` | **`1.28`** / `1.99` | **`Yok`** (`0` yanlış) / `0.58 sa` *(Farnebäck yanlış alarm!)* | **`TV-L1: 0`** | **`%100`** (`de4f6249` / `c25b77a0`) |

![Wageningen NPEC Kinoa 2-Fazlı Ekstrem Harici Kuraklık Doğrulama Paneli (Pasto & Bastille vs Sağlıklı Kontroller)](gorseller_final/6_harici_npec_kinoa_kanit.jpg)

![Wikimedia Fittonia albivenis 3.5 Saatlik Ekstrem Ters-Fizyoloji (Sulama Canlanması) ve Beyaz Mozaik Damar PC GUI v2 Kanıtı (TV-L1: 0 Yanlış Alarm, Orta Kare Green %99.5)](gorseller_final/7_harici_fittonia_canlanma_kanit.png)

---

## 8. Yapılandırılmış Hata Analizi (`Tip-1 .. Tip-4`), Risk Yönetimi (`R01 .. R06`), Sınırlar ve Gelecek Çalışmalar

### 8.1 Dört Sınıflı Kök Neden Hata Analizi (`Tip-1 .. Tip-4`)

| Hata Sınıfı | Kök Neden | Önlemsiz Hata | Uygulanan Çözüm ve Sonrası | Kalan Sınır / Maliyet |
|---|---|---|---|---|
| **Tip-1: Yaprak Örtüşmesi (*Self-Occlusion*)** | Üst yaprağın alt yaprak üzerine kaymasıyla doku kaybolur, sınırda sahte negatif diverjans oluşur | `MAE = %24.77` | `B3` ileri-geri güven haritası (`%82–%89` yakalama) + yoğun örtüşmede `R06` → **`MAE = %4.75`** (`-%80.8`; yoğun `> %40` örtüşmede `TV-L1 + R06`: `%25.11 → %13.80`) | `+%95–105` çift-yönlü akış süresi (`Q01 ≤ 1.80 sn` içinde); çevredeki `~15 px` bantta kalan sahte küçülme ve kaba-ince hizalamanın kapanan maskeyi küçülme sanması (`M02` notu) |
| **Tip-2: Toprakta Yosun / Yeşil Arka Plan** | Nemli toprakta yeşil alg/yosun veya yeşil su borusu `ExG`'ye sızar | Ham `ExG mIoU = 0.8031` | `M01` bağlı bileşen + rozet merkez Öklid kısıtı → **`mIoU = 0.9606`** (`%100` yosun reddi) | `komatsuna_p01` test sol kenar yeşil borusu (`mIoU = 0.9133`) test sızıntısı yapmamak için şeffaf bırakıldı |
| **Tip-3: Hızlı Sirkadiyen Sıçrama (`> 15 px`)** | Büyük yer değiştirme (`33.7 px`) doğrusal akış varsayımını bozar | `EPE = 7.1155 px` (`M02`: `%18.5`) | Kaba-ince piramit + maske afin ön-hizalama → **`EPE = 0.8263 px`** (`-%88.4`; `M02`: `0.2 px / %1.8`) | `F02 ≤ 1.25 px` altında; ancak yoğun örtüşmede maske küçülmesiyle etkileşebilir |
| **Tip-4: Speküler Yaprak Parlaması (`≥ 250`)** | Islak yaprakta `255` doygun LED yansıması uzamsal gradyanı sıfırlar | `EPE = 0.9660 px` | `M01` Telea *inpainting* + `M02` `remove_glare` → **`EPE = 0.6104 px`** (`-%36.8`) | Çok büyük parlama lekelerinde (`> 20 px`) veya yumuşak kenarlı yapay parlamalarda etki sınırlı |

![Tip-1..4 Kök Neden Hata Taksonomisi Görsel Tanı Paneli](gorseller_final/3_tip1_4_hata_taksonomisi.jpg)

### 8.2 Risk Yönetimi (`R01 .. R06`) Tetiklenme ve Devreye Alınan B / C Planları

| Risk | Tetiklenme Durumu ve Devreye Alınan B / C Planı |
|---|---|
| **`R01` (Dokusuz İç & Basamaklama)** | Hafta 2'de kalibresiz `TV-L1` (`%59.4`) basamaklaması yakalandı → `WLS` afin gradyan, Kontur-TPS (`EPE 0.215 px`) ve `C-Planı` Poligonal Green sınır akısı (`≥ %97.9` uyum; `KOMATSUNA`'da sınırdan ölçüm iç diverjanstan üstün) devreye alındı. |
| **`R02` (`15 dk` Alt-Piksel Gürültüsü)** | Hafta 3'te `Aberystwyth` `15 dk` `SNR = 1.98x < 2.0` ile tetiklendi → `ADR-02` çok-adımlı pencere (`k=8` ile `SNR = 13.72x`) uygulandı. |
| **`R03` (`RAFT` / GPU Darboğazı)** | GPU'suz CPU ortamında `OptionalRAFTM02Engine` durumu şeffaf raporlandı → **B-Planı (`R03 DIS`, `p95 0.571 sn`)** ve **C-Planı (`Çok-Ölçekli TV-L1`, `MAE %1.30`)** başarıyla devreye alındı. |
| **`R04` (Derinlik Eksikliği / `Δt = 24 sa`)** | `ADR-03` arka plan derinlik çıpalaması (`RMSE 1.68 mm`), `24 sa` eş-faz penceresi ve günlük serilerde Nyquist `γ = 0` makro-kinematik + yan sarkma hızı (`v_yan`) uygulandı. |
| **`R05` (Mikro-Kamera Titremesi)** | Saksı arka plan `ECC/ORB` (`-%93.41`, `0.1285 px`) ve mısır üst LED rafı faz korelasyonu uygulandı. |
| **`R06` (Yoğun Örtüşme & Saksı Platosu)** | `> %40` örtüşmede `TV-L1 + R06` B+C planı (`MAE -%45.04`) ve `komatsuna_p03` saksı doygunluğu kurtarması (`F1: 0.0625 → 0.8158`) uygulandı. |

### 8.3 Gizlenmeyen Olumsuz Bulgular, Dürüst Çalışma Sınırları ve Gelecek Çalışmalar (*Future Work*)

> **Şeffaf Sınırlar (Gizlenmeyen Olumsuz Bulgular):**
> 1. **Tam Zincir Zor Senaryolar:** `M03` gerçek akışla `≤ %0.07` hata üretirken, `M01 → M02 → M03` tam zincirinde ağır gölge (`%23`), parlama ve yoğun örtüşme çiftlerinde `F03 ≤ %5` henüz her çiftte sağlanmamaktadır (`outputs/m02/bilesen_deneyi/failures.csv` ve `tests/test_m03_accuracy.py` içindeki `1 strict xfail`).
> 2. **Çözünürlük, Doku ve Yeni Yaprak Sınırı:** Düşük çözünürlüklü düz `KOMATSUNA`'da (`190×166 px`) `TV-L1` büyümeyi yaklaşık yarı yarıya eksik ölçerken `Farnebäck (TAM)` üstündür; ayrıca yoğun optik akış yalnızca var olan yaprağın yüzey genişlemesini ölçer, *de novo* yeni yaprak açılmasını göremez.
> 3. **Örneklem, Kadraj ve Ekstrem Spektral Kısmi Maskeleme:** Mısır `Deneme 3` `F1 = 0.86` yalnızca `7` aralıktan hesaplanmıştır (`Trial 001` `+6 gün` ve `KOMATSUNA` `+56 sa` ile desteklenmiştir). `komatsuna_p03` doygun kontrolde `5` uyarı, `maize_t01_p04` sağ kadraj taşması, `komatsuna_p01` sol yeşil boru (`mIoU = 0.9133`) ve ekstrem karanlık/mumlu NPEC Kinoa'da (`B > G`) sıfır-ayar `M01` klorofil bekçisinin yalnızca parlak yeşil alt yaprakları (`%3.9–%18.8`) maskelemesi şeffafça kayıt altına alınmıştır.

- **Gelecek Çalışmalar (*Future Work*) Yol Haritası:**
  1. **Maskeleme Öncesi Fotometrik Beyaz Dengesi & Spektral-Bağımsız ROI:** Ekstrem karanlık/mumlu (`B > G`) veya beyaz mozaik damarlı türlerde tam kanopi kapsamı için pozlama/beyaz dengesi normalizasyonunun ROI maskelemesi öncesine alınması ve hafif `SAM-2 / U-Net` örnek segmentasyonu entegrasyonu.
  2. **Otomatik Geliştirme-Kümesi Motor Seçicisi:** Her yeni veri setinin `dev` bitkilerinde maske-taşıma `IoU`'sunu ölçerek düşük çözünürlüklü düz yapraklarda `Farnebäck (TAM)`, dokulu/örtüşmeli serilerde `TV-L1 + R06`, hız kritik serilerde `R03 DIS` seçen otomatik yönlendirici.
  3. **Örnek Bazlı Yaprak Takibi (*Instance Tracking*) ve Monoküler 4B Genişletme:** Yeni yaprak çıkışlarını büyüme hesabına katmak için yaprak-kimliği eşleştirme ve saf RGB seralarda arka plan çıpalı `Depth Anything V2` ile donanımsız tam 4B sahne akışı.

---

## 9. Süreç Yönetimi, Üretken Yapay Zekâ (AI) Şeffaflığı, Nihai Kabul Matrisi (`7/7`), Tekrarlanabilirlik ve Kaynakça

### 9.1 10 Haftalık Mühendislik Yaşam Döngüsü, PR İzlenebilirliği ve Üretken Yapay Zekâ (AI) Şeffaflık Kaydı

Geliştirme süreci 10 hafta boyunca Trello iş kartlarına (`#1 .. #23`) ve GitHub Pull Request (`PR #1 .. PR #16`) çapraz kod inceleme disiplinine bağlı yürütülmüştür (`Hafta 1–2`: Problem/Veri/Simülatör → `Hafta 3–4`: `ADR`/4B Seri → `Hafta 5`: Tek Komutlu MVP Ara Savunması → `Hafta 6–7`: `R03/R06` & Gerçek Kuraklık → `Hafta 8–9`: Ablasyon, Hata Analizi, `PC GUI v2`, `S1–S8` → `Hafta 10`: Ekstrem Harici Doğrulama & Birleştirilmiş Final Raporu). Dersin AI şeffaflık kuralları gereği üretken yapay zekâ araçlarının kullanım sınırları ve doğrulama kanıtları aşağıda açıkça beyan edilmiştir:

| AI Şeffaflık Boyutu | Projedeki Somut Uygulama ve Doğrulama Kanıtı |
|---|---|
| **1. Nerede Destek Alındı?** | Yardımcı veri dönüştürücü/görselleştirme betikleri, `Tkinter` yerleşim iskeleti, rapor PDF HTML/CSS derleyicisi ve tekrarlı test şablonlarında AI araçlarından destek alınmış; bu katkılar Git geçmişinde **`[AI]` ön ekiyle** (ör. `[AI] #20`, `[AI] #21`, `[AI] #22`, `[AI] #23`) açıkça etiketlenmiştir. Çekirdek `M02` deney hattı (`src/m02/`), `M03` kinematik/mısır alarmı (`src/m03/`) ve çapraz test kararları ekip üyelerince doğrudan sahiplenilmiştir. |
| **2. Hangi Hatalı / Eksik İlk Yaklaşımlar Yakalanıp Reddedildi?** | (a) Klasik maskesiz `σ = 2` Gauss yumuşatma önerisinin yaprak kenarında `%7.9` hata ürettiği `tests/test_m03_accuracy.py` ile yakalanıp reddedilmiş, **türev-sonrası maskeli yumuşatma (`PR #11`, `%0.07`)** ile değiştirilmiştir. (b) `write_standard_plant_sequence` içinde eski kare/maske silmeden yazma hatası 9. haftada `Aberystwyth mIoU = 0.8971` düşüşüyle yakalanıp temizleme + regresyon testiyle **`0.9364`**'e düzeltilmiştir. (c) `M03` mısırda ilk yüzde büyüme formülünün boy farkından yanlış alarm verdiği görülüp `gunluk_buyume_miktari` (piksel büyüme) çözümüne geçilmiştir. (d) Harici NPEC Kinoa'da ilk 13 günlük pencerenin sağlıklı büyüme fazını içermediği fark edilip 24 günlük **2-fazlı (`Büyüme → Kuruma`)** deney tasarımına yükseltilmiştir. |
| **3. Bağımsız Doğrulama Nasıl Yapıldı?** | Hiçbir kod veya metrik doğrulamadan kabul edilmemiştir: tüm iddialar `500` çiftlik analitik `T-VER-01` Jacobian testi, `3` ekip üyesinin karşılıklı çapraz test paketleri (`192 passed, 1 strict xfailed`), ayrılmış `test` kümelerinde `%100 SHA-256` determinizm kontrolü ve bağımsız `PR` kod incelemeleriyle kanıtlanmıştır. |

### 9.2 Eşzamanlı Kabul Testi İzlenebilirlik Matrisi (`7/7 GEÇTİ` — Ayrılmış `test`, `seed = 42`)

| Kod | Gereksinim | Hedef Eşik | Ölçülen Doğrulanmış Nihai Sonuç | Durum |
|---|---|---|---|---|
| **`F01`** | Arka Plan İzolasyonu & Işık Normalizasyonu | `mIoU ≥ 0.92`; gama sapması `≤ %5.0` | Birleşik `test mIoU = 0.9306` (`Aberystwyth test: 0.9364`, `KOMATSUNA: 0.9133`); gama sapması **`%0.178`** | **GEÇTİ** |
| **`F02`** | Yoğun Elastik Optik Akış & 4B Sahne Akışı | Saf `EPE ≤ 0.20 px` (`≥ %75` düşüş); Birleşik `≤ 1.25 px` | `TV-L1`: Saf **`0.1424 px`** (`-%94.0`), Birleşik **`0.4725 px`** (`M02` 48-çift: `0.42 px`) \| `R03 DIS`: **`0.0895` / `0.2044 px`** | **GEÇTİ** |
| **`F03`** | Kinematik Diverjans & Poligonal Green | `MAE ≤ %5.0`; Green `≥ %95.0` | `M03` gerçek akış en kötü **`%0.07`**; `T-VER-01`: `TV-L1 %0.45`, `DIS %0.69`; 4-Grup Green: **`%97.94 – %99.37`** | **GEÇTİ** |
| **`F04`** | Sirkadiyen Anomali & Erken Stres Tespiti | Renkten `≥ 24 sa` önce; `F1 ≥ 0.88` | `KOMATSUNA test`: **`+56.0 sa (F1 = 0.9508)`** \| Gerçek Mısır `Trial001`: **`+144.0 sa (+6 gün)`** (`Deneme 3` `2–3` `F1 = 1.00`) \| Ekstrem Harici Kinoa (`TV-L1`): `Pasto 288 sa`, `Bastille 528 sa` (`0` Faz-1 / kontrol & *Fittonia* alarmı) | **GEÇTİ** |
| **`F05`** | `PC GUI v2` & Deterministik Raporlama | `SHA-256 = %100`; geçiş `p95 ≤ 200 ms` | 3-Motor, 4-Grup, Kinoa & *Fittonia* **`%100 SHA-256`**; Önbellek `0.097 ms`; **Uçtan Uca Tk Çizim: `PIL 20.20 ms` / `PPM P6 27.12 ms`** | **GEÇTİ** |
| **`Q01`** | `1024×1024` HD İşlem Süresi | `p95 ≤ 1.80 sn/çift` | `TV-L1: 1.201 sn`, `Farnebäck: 1.224 sn`, `R03 DIS: 1.246 sn` (`Intel Core i7-13700HX`, Win 11 CPU) | **GEÇTİ** |
| **`Q02`** | Hata Dayanıklılığı (*Robustness*) | `0` çökme; yapılandırılmış hata kodu | `S1–S8` stres **`8/8`**, Sinan `M01` çapraz **`12/12`**, `M02` Q02 **`11/11`**, Ekip duman **`6/6`**, tüm depo **`192 passed, 1 xfailed`** | **GEÇTİ** |

![Nihai F01-Q02 Kabul Matrisi, Uçtan Uca Tkinter Çizim ve 3-Motor Gecikme Özeti](gorseller_final/5_f01_q02_kabul_ve_gecikme.png)

### 9.3 Tek Komutla Yeniden Üretim Rehberi (`requirements.txt` Sabitlenmiş Sürümler, `seed = 42`)

| İşlem | PowerShell Komutu |
|---|---|
| Tüm otomatik test paketi (`192 passed, 1 xfailed`) | `.\.venv\Scripts\pytest.exe` |
| Giydirilmiş `PC GUI v2` canlı açılış & headless duman testi | `.\.venv\Scripts\python.exe scripts/launch_week9_pc_gui.py` \| `--headless-smoke` |
| Eşzamanlı `F01–Q02` kabul kapısı & `S1–S8` stres bataryası | `.\.venv\Scripts\python.exe scripts/evaluate_week9_acceptance_and_stress.py` |
| Tablo 6.2 gerçek doku ablasyonu & `Tip-1..4` hata analizi | `.\.venv\Scripts\python.exe scripts/evaluate_week8_ablation_and_errors.py` |
| `M02` tüm yöntem, bileşen ve `KOMATSUNA` sonuç tabloları | `.\.venv\Scripts\python.exe scripts/m02_sonuc_tablolari.py` |
| Harici ekstrem NPEC Kinoa & *Fittonia* doğrulaması | `.\.venv\Scripts\python.exe scripts/import_external_plant_data.py --fetch-npec-quinoa` |
| Herhangi bir özel fotoğraf klasörü veya `.mp4/.ogv` aktarımı | `.\.venv\Scripts\python.exe scripts/import_external_plant_data.py --input <YOL> --out-dir <HEDEF> --dt-hours 1.0 --run-check` |
| Bu final raporunun PDF sürümünü yeniden derleme (`12–18 sf`) | `.\.venv\Scripts\python.exe scripts/build_final_report_pdf.py --refresh-images` |

### 9.4 Kaynakça ve Açık Veri Arşivleri

1. **Bell, J., & Dee, H. M. (2016).** *Aberystwyth Leaf Evaluation Dataset.* Zenodo. `https://doi.org/10.5281/zenodo.168158`
2. **Uchiyama, H., et al. (2017).** *An Easy-to-Setup 3D Phenotyping Platform for KOMATSUNA Dataset.* ICCV Workshop on Computer Vision Problems in Plant Phenotyping (CVPPP).
3. **Madsen, S. L., et al. (2020).** *Open Plant Phenotyping Database (OPPD).* Remote Sensing, 12(8), 1246. `https://doi.org/10.3390/rs12081246` & Zenodo `7501825`.
4. **Banerjee, B. P., et al. (2024).** *NC State Maize Drought Stress Time-Lapse Dataset (NGB Side-View).* Zenodo. `https://doi.org/10.5281/zenodo.10991581`
5. **Gaggion, N., et al. (2024).** *ChronoRoot 2.0: High-Frequency NIR Arabidopsis Multi-Organ Time-Lapse Benchmark.* GigaDB (`10.5524/102804`) & HuggingFace.
6. **van Vlaardingen, M., et al. (2026).** *Image-based Trait Extraction in Chenopodium quinoa under Drought Stress (Wageningen NPEC).* Journal of Experimental Botany. `https://doi.org/10.1093/jxb/erag358` (`CC BY 4.0`).
7. **Eugster, S. A. (Wikimedia Commons).** *Fittonia albivenis Watering & Turgor Recovery Time-Lapse (3.5 h, 1920×1200).* `https://commons.wikimedia.org/wiki/File:Fittonia_watered.ogv` (`CC BY-SA 3.0`).
8. **Zach, C., Pock, T., & Bischof, H. (2007).** *A Duality Based Approach for Realtime TV-L1 Optical Flow.* DAGM; **Farnebäck, G. (2003).** *Two-Frame Motion Estimation Based on Polynomial Expansion.* SCIA; **Kroeger, T., et al. (2016).** *Fast Optical Flow using Dense Inverse Search (DIS).* ECCV.
9. **Telea, A. (2004).** *An Image Inpainting Technique Based on the Fast Marching Method.* J. Graphics Tools; **Evangelidis, G. D., & Psarakis, E. Z. (2008).** *Parametric Image Alignment Using Enhanced Correlation Coefficient Maximization.* IEEE TPAMI; **ISO/IEC/IEEE 29148 (2018).** *Systems and Software Engineering — Requirements Engineering.*
