# Hafta 1–2 Mühendislik Teslimatı: Problem Tanımı, Gereksinimler ve Veri Hattı Dokümanı

**Proje Adı:** Zaman-Atlamalı (Time-Lapse) Görüntü Dizilerinde Elastik Optik Akış ve Kinematik Alan Analizi ile 4B Bitki Büyüme Dinamiği ve Erken Stres Tespiti  
**Proje Ekibi:** Ahmed Taha Özpınar (`M01` & `T-VER-01`), Ahmet Eren Aktaş (`M02` & `T-VER-02`), Sinan Kabak (`M03–M04` & `T-ROB-01`)  
**Teslimat Kapsamı:** Rapor Bölüm 8.2 (1–2. Hafta Kilometre Taşı) & Bölüm 8.3 (4 Temel Mühendislik Savunma Sorusu)

---

## 1. Teknolojiden Bağımsız Çekirdek Problem Tanımı ve Kapsam Sınırları

### 1.1 Çekirdek Mühendislik Problemi
Değişken sera/laboratuvar aydınlatması ve yaprakların birbirini kısmen örtmesi (*self-occlusion*) altında, ardışık bitki görüntülerinden piksel düzeyinde gerçek yüzeysel büyüme hızını (diverjans) ve yaprak açısal çöküşünü (turgor kaybını) nicel olarak ölçerek, su veya besin stresini yaprakta gözle görülür renk değişimi (kloroz/sararma) oluşmadan **en az 24 saat önce** güvenilir biçimde tespit etmek.

### 1.2 Mevcut Yaklaşımların Yetersizliği ve Kapsam Kararları

| Mühendislik Sorusu | Kanıta Dayalı Teknik Karşılığı |
|---|---|
| **Gerçek kullanıcı ve iş akışı** | Bitki ıslah laboratuvarları, tohum Ar-Ge merkezleri ve kontrollü sera üreticileri. Cetvel/kumpasla yapılan tahribatlı veya kloroz bekleyen gecikmeli gözlemi otomatik, tahribatsız ve erken uyarı üreten bir boru hattına dönüştürür. |
| **Mevcut çözüm neden yetersiz?** | Klasik sistemler tekil kare renk indekslerine (`ExG`, `NDVI`) veya 2B maske alanı farkına dayanır. Yaprak kameraya doğru `15°` dikleştiğinde 2B izdüşüm alanı `cos(15°) ≈ 0.966` oranında daralır ve statik sistemler bitkinin küçüldüğünü sanır. Ayrıca kuraklıkta hücre içi turgor basıncı ilk `6–12` saatte düşerken klorofil yıkımı `48–72` saat sonra başlar. |
| **En zor teknik belirsizlik** | Homojen yaprak içi dokuda optik akışın *Açıklık Problemi* (*Aperture Problem*) ve basamaklama (*staircasing*) üretmesi; gün içi ışık değişimlerinin *Parlaklık Sabitliği Varsayımını* bozarak durağan toprak/yaprak piksellerinde sahte hız vektörleri oluşturması. |
| **10 haftalık kapsam sınırları** | Dahil: `M01`–`M04` modüler görüntü işleme hattı, 3 akış motoru karşılaştırması (`Farnebäck`, `TV-L1`, `RAFT+4B`), ablasyon deneyleri ve masaüstü analiz arayüzü (`Streamlit/PyQt6` + CLI). Kapsam dışı: Gömülü IoT kamera donanımı tasarımı ve tarla tipi İHA/uydu görüntüleme. |

---

## 2. Gereksinimler, Kalite Kısıtları ve Kabul Testi İzlenebilirlik Matrisi

| Kod | Gereksinim Tanımı | Ölçülebilir Kabul Eşiği | Doğrulama Veri Kümesi | Modül & Test ID |
|---|---|---|---|---|
| **F01** | Arka Plan İzolasyonu ve Aydınlatma Normalizasyonu | Yaprak maskesi `mIoU >= 0.92`; yapay gama bozulması altında parlaklık sapması `<= %5.0` | Aberystwyth, KOMATSUNA & UNL-CPPD GT Maskeleri | `M01` / `T-UNIT-01` |
| **F02** | Yoğun Elastik Optik Akış ve 4B Sahne Akışı | Eğilme+büyüme kümesinde `EPE <= 1.25 px`; saf alt-piksel büyümede `EPE <= 0.20 px` (sıfır-akışa göre `>= %75` hata düşüşü) | `500` Çift Sentetik Bükülme Kümesi | `M02` / `T-VER-01` |
| **F03** | Kinematik Büyüme (Diverjans) ve Sarkma (Curl) Hesabı | Bağıl Diverjans `MAE <= %5.0`; örtüşmeyen üst yapraklarda poligonal Green Teoremi sınır akısı uyumu `>= %95` | Sentetik Küme & KOMATSUNA RGB-D | `M03` / `T-VER-02` |
| **F04** | Sirkadiyen Anomali ve Erken Stres Tespiti | `ExG` renk indeksine kıyasla `>= 24 saat` erken tespit ve Stres Sınıflandırma `F1 >= 0.88` | Kontrollü Kuraklık Serisi, OPPD & UNL-CPPD | `M03` / `T-VAL-01` |
| **F05** | Masaüstü Analiz Arayüzü ve Otomatik Raporlama | Sabit tohum (`seed=42`) ile 2 ardışık çalışmada `%100` aynı metrik çıktısı; arayüz kare geçiş tepkisi `<= 200 ms` | Tüm Ayrılmış Test Kümeleri | `M04` / `T-SYS-01` |
| **Q01** | İşlem Süresi (Gecikme Kısıtı) | `1024x1024 px` kare çifti başına tek GPU / 8-çekirdek CPU üzerinde `p95 <= 1.8 sn/çift` | Aberystwyth HD Test Alt Kümesi | `M02–M04` / `T-PERF-01` |
| **Q02** | Hata Dayanıklılığı (*Robustness*) | Gece karesi (`parlaklık < 15`), periyot aşımı (`dt > 2x`), `NaN`/bozuk dosyada `0` çökme; `ERR_INVALID_FRAME` / `ERR_CORRUPT_INPUT` üretimi | Sentetik Bozuk/Negatif Test Kümesi | `M01` / `T-ROB-01` |

---

## 3. Veri Hattı Mimarisi ve Sızıntısız Bölme Protokolü (`M01`)

### 3.1 Açık Erişimli Benchmark Veri Grupları ve `%60 / %20 / %20` Plant-ID Ayrımı
Aynı fiziksel bitkinin farklı saatlerdeki veya farklı kamera açılarındaki karelerinin hem geliştirme (`dev`) hem doğrulama/test (`val`/`test`) kümelerine düşmesini kesin olarak önlemek için `src/m01/splitter.py` ile **Plant-ID Disjoint Split** uygulanmıştır:

| Veri Grubu | Modalite & Örnekleme (`Δt`) | Bölme Manifestosu (`data/splits/`) | Dağılım (`dev / val / test`) | Özel Sızıntı & Bütünlük Koruması |
|---|---|---|---|---|
| **1. Aberystwyth Leaf** | RGB (`2592x1944` tepsi -> `20` x `380x380` ROI), `Δt = 0.25 sa` | `aberystwyth_20pots_split.json` | `12 / 4 / 4` saksı | Dosya adından zaman ayrıştırma ile gece fotoperiyodu boşlukları korunur; `24 sa` eş-faz (`iso-phase`) çiftleyici çalışır. |
| **2. KOMATSUNA RGB-D** | RGB + `16-bit` Derinlik (`mm`) + GT Maske, `Δt = 4.0 sa` | `komatsuna_5plants_split.json` | `3 / 1 / 1` bitki | `Z <= 0` delikleri ve `3 px` sınır uçuşan pikselleri (*flying pixels*) otomatik temizlenir. |
| **3. OPPD Kuraklık & UNL-CPPD (Dataset B)** | RGB Kuraklık + UNL-CPPD `0°` ve `90°` Yan Görünüm, `Δt = 24.0 sa` | `oppd_unl_sideview_split.json` | `16 / 4 / 6` yan-dizi (`13` mısır: `8 / 2 / 3`) | Kök bitki kimliği gruplaması ile aynı mısırın `side0` ve `side90` görünümlerinin farklı kümelere sızması engellenir (`verify_dataset_directory` ile doğrulandı). |
| **4. ChronoRoot 2.0 & CVPPP** | Tek-kanallı `NIR` (`Δt = 0.25 sa`) + GT Maske & RGB Rozet | `chronoroot_cvppp_split.json` | `6 / 2 / 2` plaka | `M01` renk filtresini bypass ederek doğrudan yoğunluk/GT maskesiyle sirkadiyen çapraz doğrulama sağlar. |

### 3.2 Standart Veri Şeması ve Boru Hattı Sözleşmesi
Tüm veri setleri `scripts/prepare_datasets.py --convert` aracılığıyla aşağıdaki tekil dizin yapısına dönüştürülür ve `src/common/contracts.py` sözleşmeleri üzerinden akar:

```text
data/processed/{dataset_name}/{plant_id}/
├── rgb_0000.png ... rgb_NNNN.png       # 8-bit RGB veya NIR görüntü dizisi
├── depth_0000.png ... depth_NNNN.png   # Opsiyonel: 16-bit PNG derinlik haritası [mm]
├── mask_0000.png ... mask_NNNN.png     # Opsiyonel: Ground-Truth ikili/örnek yaprak maskesi
└── timestamps.csv                      # frame_id, timestamp_iso, elapsed_hours, condition
```

---

## 4. Merkez-Odaklı Sentetik Büyüme Simülatörü (`T-VER-01`)

Gerçek bitki videolarında piksel bazlı gerçek hız alanı (*ground-truth optical flow*) insan gözüyle etiketlenemeyeceği için, en riskli teknik belirsizliği 1. haftadan izole etmek üzere `src/verification/synthetic_simulator.py` geliştirilmiştir. Yaprak kütle merkezi $\mathbf{x}_c = (x_c, y_c)$ etrafında tanımlanan homografi dönüşümü:

$$\mathbf{x}' = \mathbf{x}_c + (1 + \alpha)(\mathbf{x} - \mathbf{x}_c) \implies \mathbf{d}(x, y) = \mathbf{x}' - \mathbf{x} = \bigl(\alpha(x - x_c),\; \alpha(y - y_c)\bigr)$$

Sol-üst köşe $(0, 0)$ orijinli ölçeklemenin aksine merkezde yapay küresel ötelemeyi sıfırlar ($\mathbf{d}(\mathbf{x}_c) = \mathbf{0}$) ve birim zaman adımında ($\Delta t = 1\text{ saat}$) her iç yaprak pikselinde analitik olarak sabit alansal genişleme oranı üretir:

$$\nabla \cdot \mathbf{V} = \frac{\partial u}{\partial x} + \frac{\partial v}{\partial y} = \alpha + \alpha = 2\alpha \in \{0.02,\; 0.05,\; 0.10\}$$

Düzlem içi dönme ($\phi \in [4^\circ, 5^\circ]$) ve düzlem dışı perspektif eğilme ($\theta \in [4^\circ, 5^\circ]$) eklendiğinde ise simülatör tam projektif Jacobian izini analitik olarak hesaplar ve ters eşleme (`cv2.INTER_LANCZOS4`) ile deliksiz $I_{t+1}$ karesi üretir.

---

## 5. Haftalık Mühendislik Savunması: 4 Standart Soru ve Doğrulama Kanıtları

### 1) Çözülen Teknik Problem
1. Farklı çözünürlük, örnekleme periyodu (`15 dk`, `4 sa`, `24 sa`) ve modaliteye (`RGB`, `RGB-D`, `NIR`) sahip 4 benchmark veri setinin veri sızıntısı ve gece boşluğu kaybı olmadan tek bir tip-güvenli ön-işleme hattında (`M01`) birleştirilmesi.
2. Optik akış algoritmalarının alansal büyüme hızını ($\nabla \cdot \mathbf{V} = 2\alpha$) ne kadar doğru ölçebildiğini test edecek analitik Ground-Truth hız haritalı `500` çiftlik doğrulama kümesinin (`T-VER-01`) oluşturulması.

### 2) Tasarım Kararı ve Gerekçesi
- **Merkez-Odaklı Ters Eşleme (`T-VER-01`):** Görüntü sol-üst köşesinden ölçeklendiğinde yaprak merkezinde `5–10 px` sahte öteleme oluştuğu için dönüşüm yaprak kütle merkezi $\mathbf{x}_c$ etrafında kuruldu; pikseller arası boşluk oluşmaması için ileri akış analitik tutulurken görüntü `H^{-1}` ile örneklendi.
- **Çift Aşamalı ROI + Erozyon (`ADR-01`) ve Arka Plan ECC Hizalama (`R05`):** Yaprak-toprak sınırındaki Scharr türev sıçramasını kesmek için maskeye `2 px` morfolojik sınır erozyonu uygulandı; kamera mikro-titremesi bitki maskesi dışındaki durağan topraktan `ECC` (`ORB+RANSAC` yedekli) ile telafi edildi.
- **Gradyan Ağırlıklı WLS Afin Diverjans (`ADR-04`):** Tekil piksel türevlerindeki gürültüyü ve basamaklamayı bastırmak için yaprak ROI üzerinde $u = a_1 x + b_1 y + c_1$, $v = a_2 x + b_2 y + c_2 \implies \nabla \cdot \mathbf{V} = a_1 + b_2$ ağırlıklı en küçük kareler çözücüsü gerçeklendi.

### 3) Doğrulama Kanıtı (`pytest` & `500` Çiftlik Benchmark Sonuçları)
Tüm birim ve entegrasyon testleri (`.\.venv\Scripts\pytest.exe` -> **`12 passed in 1.52s`**) ve `500` çiftlik sentetik doğrulama raporu (`outputs/t_ver_01_summary/t_ver_01_report.json`) çalıştırılarak aşağıdaki nicel kanıtlar elde edilmiştir:

| Doğrulama Testi / Metrik | Kabul Eşiği | Ölçülen Sonuç | Durum |
|---|---|---|---|
| **T-VER-01 Analitik GT + WLS Diverjans Bağıl Hatası (`500` çift ort.)** | `MAE <= %5.0` | **`%0.425`** | Geçti |
| **F02 Referans Farnebäck Saf Alt-Piksel Büyüme (`250` çift ort.)** | `EPE <= 0.20 px` (`>= %75` düşüş) | **`0.1319 px`** (`%90.83` hata düşüşü) | Geçti |
| **F02 Referans Farnebäck Birleşik Eğilme+Dönme+Gama (`250` çift ort.)** | `EPE <= 1.25 px` | **`0.6673 px`** | Geçti |
| **F01 Yaprak ROI Segmentasyonu + Tip-2 Yosun Eleme (`T-UNIT-01`)** | `mIoU >= 0.92` | **`mIoU >= 0.92`** (köşe yosunu elendi) | Geçti |
| **F01 Gama Bozulması (`γ = 1.38`) Altında Parlaklık Sapması** | `<= %5.0` | **`<= %5.0`** (Retinex/CLAHE + Afin kilit) | Geçti |
| **R05 Mikro-Titreme (`+2.4 px, -1.6 px`) ECC Hizalama Hatası** | Titreme bastırma | **`> %55` mutlak hata düşüşü** | Geçti |
| **Q02 Negatif Senaryolar (Gece karesi, `6 sa` kayıp, `NaN`, bozuk PNG)** | `0` çökme (`ERR_*` kodu) | **`0` çökme (`12/12` test geçti)** | Geçti |

### 4) Gelecek Haftanın (2. Hafta) Teknik Riski ve Hazır B-Planı
- **Teknik Risk (`R01`):** Referans `Farnebäck` akışı saf büyümede düşük `EPE` (`0.1319 px`) verse de birleşik eğilme + düşük büyüme (`alpha = 0.01`, `tilt = 4.5°`) çiftlerinde pencere tabanlı yerel yaklaşımdan dolayı diverjans hatası yükselmektedir; 2. haftada devreye alınacak `TV-L1` varyasyonel akışta ise aşırı düzgünleştirme ($\lambda_{\text{TV}}$) doğrusal hız gradyanını basamaklayarak (*staircasing*) sıfırlayabilir.
- **Hazır B-Planı:** Hafta 2 MVP Adım 2'de Ahmet Eren Aktaş'ın `M02` modülünde $\lambda_{\text{TV}}$ regularizasyon kalibrasyonu bu `500` çiftlik `T-VER-01` kümesi üzerinde yapılacak; yaprak içi dokusuz bölgelerde hata devam ederse yüksek gradyanlı kontur/damar noktalarından **İnce Plaka Spline (TPS) İnterpolasyonu + Gradyan Ağırlıklı WLS Afin Uydurma (`R01` B-Planı)** devreye sokulacaktır.
