# Hafta 3–4 Mühendislik Teslimatı: Modüler Sistem Mimarisi, ADR Kanıtları ve Çekirdek Algoritma Prototipi

**Proje Adı:** Zaman-Atlamalı (Time-Lapse) Görüntü Dizilerinde Elastik Optik Akış ve Kinematik Alan Analizi ile 4B Bitki Büyüme Dinamiği ve Erken Stres Tespiti  
**Proje Ekibi:** Ahmed Taha Özpınar (`M01` & `T-VER-01`), Ahmet Eren Aktaş (`M02` & `T-VER-02`), Sinan Kabak (`M03–M04` & `T-ROB-01`)  
**Teslimat Kapsamı:** Rapor Bölüm 4 (Modüler Mimari & ADR-01..04), Bölüm 5.1 Adım 2–3 ve Bölüm 8.2–8.3 (3–4. Hafta Kilometre Taşı)

---

## 1. Dört Modüllü Sistem Mimarisi ve Hata Davranışı Sözleşmesi

Sistem, modüller arasında bozuk veya kalibrasyonsuz tensör aktarımını engellemek amacıyla `src/common/contracts.py` ve `src/common/errors.py` üzerinden kesin veri sözleşmeleriyle (`dataclass(slots=True)`) birbirine bağlanan 4 bağımsız katmandan oluşur:

```mermaid
flowchart LR
    RAW["RawFramePair<br/>(RGB / RGB-D / NIR + Δt)"] --> M01["M01: Ön-İşleme & ROI<br/>(Tepsi Kırpma, ECC, Retinex, Erozyon)"]
    M01 -->|"M01Output"| M02["M02: Elastik Optik Akış<br/>(Farnebäck | TV-L1 | TPS | RAFT)"]
    M02 -->|"M02Output"| M03["M03: Kinematik & Stres<br/>(Scharr, WLS Afin, Green, Φ_stres)"]
    M03 -->|"M03Output"| M04["M04: Raporlama & PC GUI<br/>(JSON/CSV + Etkileşimli Arayüz)"]
    M01 -.->|"Parlaklık < 15 / Δt > 2x / Alan < %1"| ERR["ERR_INVALID_FRAME<br/>(Akış Hesabı Atlanır)"]
```

| Modül | Girdi / Çıktı Sözleşmesi | Temel Algoritmik Sorumluluk | Fail-Safe (Hata Davranışı) |
|---|---|---|---|
| **M01** (`src/m01/`) | `RawFramePair` -> `M01Output` | `2560x1920` tepsi -> `20 x 380x380` saksı kırpma, arka plan `ECC/ORB` hizalama (`R05`), `ExG + CIE L*a*b*` + Tip-2 yosun eleme, `2 px` sınır erozyonu (`ADR-01`), arka plan çıpalı gama + `LAB Retinex/CLAHE` ışık eşitleme ve `3 px` derinlik temizliği. | Gece karesi (`μ < 15`), veri kaybı/gece atlaması (`Δt > 2×` periyot) veya bitki alanı `< %1` ise `ERR_INVALID_FRAME`; `NaN`/bozuk dosyada `ERR_CORRUPT_INPUT`. |
| **M02** (`src/m02/`) | `M01Output` -> `M02Output` | Çok-ölçekli piramit optik akış (`Farnebäck`, `DualTVL1`, `Kontur-TPS`), zaman-normalize 2B/4B hız vektör alanı $\mathbf{V} = (u, v, w)$ `[px/saat]` ve ileri-geri örtüşme güven haritası $C(x, y) \in [0, 1]$. | $\|\mathbf{d}_f(\mathbf{x}) + \mathbf{d}_b(\mathbf{x} + \mathbf{d}_f)\|_2 > \tau_{\text{occ}}$ örtüşme pikselleri ve $Z \le 0$ delikleri $C(x,y) = 0$ olarak işaretlenir. |
| **M03** (`src/m03/`) | `M01Output + M02Output` -> `M03Output` | `3x3` Scharr kısmi türevleri, gradyan-ağırlıklı `WLS` afin diverjans ($\nabla \cdot \mathbf{V} = a_1 + b_2$), poligonal Green sınır integrali, `24 sa` eş-faz (`iso-phase`) net büyüme ve sirkadiyen stres indeksi $\Phi_{\text{stres}}(t)$. | Güvenilir piksel oranı `< %50` ise `WARN_LOW_CONFIDENCE` bayrağı üretir; gece boşluklarını `It -> It+24sa` eş-faz penceresiyle kapatır. |
| **M04** (`src/m04/`) | `M03Output` -> `JSON/CSV` & `GUI` | Sabit tohumlu (`seed=42`) tekrarlanabilir deney tabloları (`EXP-0`, `ABL-1..4`), diverjans ısı haritaları ve erken stres zaman serisi görselleştirmesi. | `NaN`/`Inf` veya geçersiz dizinde kullanıcıya açık hata diyaloğu ve yapılandırılmış hata kaydı sunar. |

---

## 2. Mimari Karar Kayıtları (ADR-01 .. ADR-04) ve Deneysel Kanıtlar

| ADR Kodu | Değerlendirilen Seçenekler | Seçilen Mimari Karar | Doğrulanan Deneysel Kanıt (`pytest` & Gerçek Veri) |
|---|---|---|---|
| **ADR-01** *(Sınır Artefaktı ve Toprak Gürültüsü)* | **S1:** Tüm karede akış hesaplayıp sonradan maskelemek.<br/>**S2:** Akış öncesi arka plan nötrleme + akış sonrası `2 px` morfolojik sınır erozyonu. | **Karar: S2.** Yaprak hareket ederken durağan toprakla birleştiği keskin sınırda Scharr türev çekirdeği yapay hız uçurumu üretir. Çift aşamalı ROI + `2 px` erozyon bu sıçramayı keser. | Gerçek **Aberystwyth** rozetlerinde sınır diverjans `RMSE` hatası `0.3170`'ten `0.1109`'a düştü (**`-%64.77` azalma**; kabul eşiği `>= %40.0` sağlandı — `week3_adr_r05_r02_report.json`). |
| **ADR-02** *(Örnekleme Aralığı ve Alt-Piksel SNR)* | **S1:** Sabit ardışık `(t, t+1)` kare çifti.<br/>**S2:** Ortalama yer değiştirmeyi `1.0–4.0 px` bandına taşıyan adaptif adım `(t, t+k)`. | **Karar: S2.** `15 dk` (`k=1`) aralıkta büyüme `< 0.20 px` kalarak kamera sensör gürültüsüne yaklaşır (`R02`). `select_adaptive_stride_k` hareketi `[1.0, 4.0] px` bandına taşır; hızlı salınımda (`> 4.0 px`) örtüşmeyi önlemek için `k=1`'e döner. | `15 dk` (`k=1`) adımda `fg = 0.174 px`, **`SNR = 1.98x (< 2.0)`** ile `R02` tetiklendi; `k=4` (`1 sa`) adımda **`SNR = 7.09x`**, `k=8` (`2 sa`, `fg = 1.21 px`) adımda **`SNR = 13.72x`** seviyesine çıkarıldı. |
| **ADR-03** *(4B Derinlik ve Sirkadiyen Eş-Faz)* | **S1:** Yalnızca RGB-D veri kullanmak.<br/>**S2:** RGB-D'de `RANSAC` düzlem + Lagrangian $\Delta z_{\text{Lag}}$; saf RGB'de arka plan çıpalaması + `24 sa` eş-faz (`It -> It+24sa`) penceresi. | **Karar: S2.** KOMATSUNA'da `Z <= 0` delikleri ve `3 px` *flying pixel* sınırı temizlenir; gece boşluklu Aberystwyth serisinde `iter_isophase_pairs(24.0)` ile hiponasti/epinasti açısal salınımı analitik olarak sıfırlanır. | Gerçek Aberystwyth `PSI_Tray031` serisinde `12.38 sa` gece boşluğu korunup `ERR_INVALID_FRAME` ile güvenli atlandı ve `24.15 sa` eş-faz çifti doğrulandı. |
| **ADR-04** *(Sayısal Türev ve Basamaklama Bastırma)* | **S1:** Ham akıştan sonlu farklar.<br/>**S2:** `3x3` Scharr + gradyan/güven ağırlıklı (`w = \|\nabla I\|_2 \cdot C`) `WLS` Afin Hız Gradyanı + Poligonal Green Teoremi. | **Karar: S2.** `TV-L1` gibi toplam varyasyon yöntemlerinin doğrusal hız gradyanını basamaklamasını (*staircasing*) bastırmak için yaprak ROI üzerinde $u = a_1 x + b_1 y + c_1$, $v = a_2 x + b_2 y + c_2 \implies \nabla \cdot \mathbf{V} = a_1 + b_2$ çözülür. | `500` çiftlik `T-VER-01` kümesinde analitik Jacobian'a karşı `WLS` öz-doğrulama hatası sentetik rozette **`%0.425`**, gerçek KOMATSUNA yapraklarında **`%0.817`** (`<= %5.0`). |

---

## 3. Gerçek Benchmark Verileri Üzerinde M01 ve Çekirdek Akış Doğrulaması

### 3.1 Çapraz Veri Seti Genelleme Testi (`F01`: KOMATSUNA -> Aberystwyth Sıfır-Ayar Aktarımı)
Rapor Bölüm 2.2 Adım 4 ve Bölüm 6.1 kuralları uyarınca `M01Config` eşikleri yalnızca KOMATSUNA `dev` kümesinde kalibre edilmiş; ardından **hiçbir parametre/eşik değiştirilmeden** Zenodo üzerinden çekilen gerçek **Aberystwyth `PSI_Tray031`** (`2560x1920` tam tepsi -> `20 x 380x380` saksı kırpımı ve 4-kanallı RGBA GT yaprak maskeleri) üzerinde çalıştırılmıştır:

| Veri Kümesi & Bölme | Bitki / Saksı Sayısı | Ortalama `mIoU` (Hedef `>= 0.92`) | Gama (`γ = 1.38`) Parlaklık Sapması (`<= %5.0`) | Mühendislik Değerlendirmesi |
|---|---|---|---|---|
| **KOMATSUNA `DEV` / `VAL` / `TEST` Genel** | `5` bitki (`300` RGB-D kare) | **`0.9223`** (`dev: 0.9249`, `val: 0.9244`, `test: 0.9122`) | **`%0.612`** | `F01` geçti; `3 px` derinlik sınırı temizliği ile ortalama yaprak mesafesi `528.7 mm` ölçüldü. |
| **Aberystwyth `DEV` (`psi_tray01`)** | `12` saksı (`9` aktif rozet, `3` boş saksı) | **`0.9419`** | **`%0.070`** | Boş toprak saksıları (`alan < %1`) `ERR_INVALID_FRAME` ile sıfır çökme ile ayrıştırıldı. |
| **Aberystwyth `VAL` (`psi_tray01`)** | `4` saksı (`2` aktif rozet, `2` boş saksı) | **`0.9507`** | **`%0.087`** | Hiçbir parametre değişikliği yapılmadan yüksek doğrulukla genelledi. |
| **Aberystwyth `TEST` (`psi_tray01`)** | `4` saksı (`3` aktif rozet, `1` boş saksı) | **`0.9364`** | **`%0.068`** | **Ayrılmış nihai test kümesinde de `mIoU >= 0.92` ve sapma `<= %5.0` eşzamanlı sağlandı.** |
| **Aberystwyth GENEL TOPLAM** | **`20` saksı (`140` ROI karesi)** | **`0.9420`** | **`%0.072`** | **Sıfır ince ayarla çapraz veri seti genellemesi (`F01` & `Q02`) kanıtlandı.** |

### 3.2 Hafta 3 `R05` Mikro-Kamera Titremesi Telafisi (Gerçek Aberystwyth Saksı Dokusu)
`scripts/evaluate_m01_week3_adr_proofs.py` ile gerçek Aberystwyth saksı karelerine `1.9503 px` normlu yapay kamera sarsıntısı uygulanmış; yaprak büyüme halesi ve sınır yansıması dışlanarak (`tray_cropper.py`) `ECC` alt-piksel hizalaması sınanmıştır:
- **Enjekte Kamera Kayması:** `1.9503 px` -> **R05 B-Planı (`ECC`) Artık Hizalama Hatası:** **`0.1285 px`** (**`-%93.41` titreme bastırma**).
- **Durağan Saksı/Toprak Optik Akışı:** Hizalamasız `1.4464 px` -> **R05 B-Planı (`ECC`) Sonrası:** **`0.0971 px`** (**`-%93.29` düşüş**, `passed_r05_subpixel_suppression = true`) | **R05 C-Planı (Medyan Hız Çıkarma):** `0.3551 px`.

### 3.3 Hafta 2–3 Çekirdek Akış Prototipi ve `R01` Analizi (`T-VER-01` Sonuç Özeti)
`scripts/evaluate_m02_verification.py` (`outputs/m02_week2_verification/m02_t_ver_01_r01_report.json`) üzerinde `M01 -> M02` boru hattında elde edilen referans metrikler:

| Akış Motoru (`OpticalFlowEngineBase`) | Saf Büyüme `EPE` (`<= 0.20 px`) | Eğilme+Büyüme `EPE` (`<= 1.25 px`) | Saf Büyüme Diverjans `MAE` (`<= %5.0`) | `R01` Merkez/Kenar Oranı (`< 3.0x`) | Toprak Sızıntısı (`0.0 px`) | Durum |
|---|---|---|---|---|---|---|
| **`baseline_farneback` (380x380 Rozet)** | **`0.0899 px`** (`-%93.2`) | **`0.5806 px`** | **`%4.30`** | **`0.25x`** (`%0` tetik) | `0.0000 px` | Damarlı rozette tüm Hafta 2 kapılarını geçti; gerçek küçük KOMATSUNA yapraklarında `4°–5°` eğilmede `EPE = 1.83 px` ile zorlanıyor. |
| **`method_a_tvl1_raw` (`λ_TV = 0.08`, Kalibresiz)** | **`0.0968 px`** (`-%92.5`) | **`0.3428 px`** | `%6.29` | **`0.29x`** (`%0` tetik) | `0.0000 px` | Büyük eğilmede en kararlı yoğun akış (`1.09 px` gerçek KOMATSUNA); alt-piksel büyümede `medianFiltering=3` basamaklaması nedeniyle `λ_TV` kalibrasyonu gerekiyor. |
| **`method_a_r01_contour_tps` (`R01` B-Planı)** | **`0.1271 px`** (`-%90.5`) | **`0.2154 px`** | `%7.90` | **`0.85x`** (`%0` tetik) | `0.0000 px` | Birleşik eğilmede en düşük `EPE` (`0.215 px`) ve sıfır basamaklama; sınır köşe yerleşimi `M02` modülünde yoğunlaştırıldığında `MAE <= %5` hedefine inecek. |

---

## 4. Haftalık Mühendislik Savunması: 4 Temel Soru (Bölüm 8.3)

1. **Çözülen Teknik Problem:** Gerçek `2560x1920` Aberystwyth çoklu-saksı tepsi karelerinin piksel-merkezli `20` saksıya kırpılması, gece fotoperiyodu boşluklarının korunması, kamera mikro-titremesinin (`R05`) yaprak büyüme halesinden etkilenmeden alt-piksel (`0.128 px`) bastırılması ve yaprak-toprak sınırındaki Scharr türev sıçramasının (`ADR-01`) `%64.77` oranında azaltılması.
2. **Tasarım Kararı ve Gerekçesi:** `ECC` arka plan maskesinde büyüyen yaprak kenarından `5 px` genişletilmiş tampon ve `8 px` dış çerçeve yansıma maskesi çıkarılarak `findTransformECC`'nin yalnızca gerçek durağan saksı/toprak dokusuna kilitlenmesi sağlandı. Benzer şekilde `R02` `SNR` hesabında `21x21` akış penceresinin hareket halesini dışlamak için `16 px` koruma bandı seçildi.
3. **Doğrulama Kanıtı:** `pytest` altında `14/14` test geçti; gerçek KOMATSUNA (`300` kare, `mIoU = 0.9223`) ve gerçek Aberystwyth (`20` saksı, `mIoU = 0.9420`, tüm bölmelerde `>= 0.92`), `ADR-01` (`-%64.77`), `R05` (`-%93.41`) ve `R02` (`SNR: 1.98x -> 13.72x`) JSON raporlarıyla doğrulandı.
4. **Gelecek Haftanın (4. Hafta) Teknik Riski ve Hazır B-Planı:** 4. haftada KOMATSUNA 10 günlük 4B (`RGB-D`) serisinde Kinect/RealSense derinlik gürültüsünün Lagrangian eksenel hız $w = \Delta z_{\text{Lag}} / \Delta t$ hesabında sahte perspektif büyüme terimi ($2\Delta z_{\text{Lag}} / (z_0 \Delta t)$) üretmesi riski bulunmaktadır. **Hazır Çözüm (`ADR-03` & `R04`):** `M01`'de hazır olan `3 px` sınır erozyonlu derinlik haritası üzerinde `M02/M03` katmanında `RANSAC` yaprak düzlemi ($Z = ax + by + c$, $\cos\theta$) uydurularak sensör gürültüsü bastırılacak; saf RGB serilerde ise `iter_isophase_pairs(24.0)` eş-faz penceresi kullanılacaktır.
