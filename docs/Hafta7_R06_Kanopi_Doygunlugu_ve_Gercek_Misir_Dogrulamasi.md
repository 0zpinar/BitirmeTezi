# Hafta 7 Mühendislik Teslimatı: `R06` Kanopi Doygunluğu / Yoğun Örtüşme Çözümü, Gerçek Yaprak Bileşen Merdiveni ve Gerçek Zenodo `10991581` Mısır Doğrulaması

**Proje Adı:** Zaman-Atlamalı (Time-Lapse) Görüntü Dizilerinde Elastik Optik Akış ve Kinematik Alan Analizi ile 4B Bitki Büyüme Dinamiği ve Erken Stres Tespiti  
**Proje Ekibi:** Ahmed Taha Özpınar (`M01` & Çapraz Doğrulama / `R04–R06` Deney Çatısı), Ahmet Eren Aktaş (`M02` — PR #6), Sinan Kabak (`M03–M04` — PR #5)  
**Teslimat Kapsamı:** Rapor Bölüm 2.1 Grup 3 (`UNL-CPPD` / Açık Yan-Görünüm Mısır Kuraklık Serisi), Bölüm 3.1 (`F02`, `F03`, `F04`), Bölüm 6.1 (Adil Bileşen Merdiveni), Bölüm 7 (`R04`, `R05`, `R06`) ve Bölüm 8.2–8.3 (**6–7. Hafta Kilometre Taşı — 7. Hafta Tamamlayıcı İterasyonu**)

---

## 1. Hafta 7 Mühendislik Ekseni ve Ekip Modül Entegrasyonu

7. hafta iterasyonu, 6. haftadan devreden üç açık mühendislik riskini ve ekip PR birleştirmelerini (`PR #5` Sinan Kabak `src/m03/stres.py` ve `PR #6` Ahmet Eren Aktaş `src/m02/engines.py` `confidence_mode="soft"`) tek bir doğrulanabilir deney çatısında kapatmıştır:

1. **Gerçek Yan-Görünüm Mısır Kuraklık Veri Hattı (`src/m01/drought_pipeline.py` & `scripts/prepare_datasets.py`):** `plantvision.unl.edu/dataset` portalının `HTTP 404` döndürmesi nedeniyle Rapor Bölüm 2.1 Grup 3 açık arşiv stratejisi uyarınca **NC State / Zenodo `10991581` (`Maize-Drought-Stress-Dataset-Raw`, Trial 001)** serisinden `10` ardışık gün (`2020-10-14 .. 2020-10-23`, $\Delta t = 24.0\text{ sa}$) `HTTP-Range` ile diske 17 GB indirmeden bellekte okunmuş; `NGB` (`R=NIR, G, B`) kameraya özel `segment_ngb_maize_roi` (`NDVI_NGB = (NIR - B)/(NIR + B) >= 0.22`) ve üst LED lamba rafından `R05` faz korelasyonlu alt-piksel hizalama (`align_sideview_top_shelf_subpixel`) ile `4` gerçek mısır dizisi standart `M01` şemasına (`data/processed/maize_sideview_real/`) ve veri sızıntısız bölmeye (`data/splits/maize_sideview_real_split.json`) aktarılmıştır.
2. **`R06` B/C-Planı ve `PR #6` Sürekli (`soft`) Güven Çapraz Doğrulaması (`src/verification/week7_r06_and_maize_validation.py`):** Yoğun çok-yapraklı örtüşmede (`> %40` alan) bölgesel yaprak ucu/üst kanopi takibi (`R06` B-Planı) ile `IQR / %15–%85` budanmış medyan toplayıcı (`R06` C-Planı) kodlanmış; `komatsuna_p03` geç evre saksı doygunluğu vakası ile gerçek `Aberystwyth test` yapraklarındaki 4 basamaklı adil bileşen merdiveni koşturulmuştur.

---

## 2. Yoğun `Tip-1` Örtüşmede (`> %40`) `R06` B/C-Planı ve `PR #6` `soft` Güven Sonuçları

Ayrılmış `Aberystwyth test` bölmesindeki gerçek rozet yaprakları (`24` kaynak, `8` yoğun zıt-yönlü iki-lob örtüşme çifti, `seed = 42`) üzerinde Ahmet Eren'in `PR #6` `confidence_mode="binary"` vs `"soft"` seçenekleri ile `R06` B/C-Planı kıyaslanmıştır (`outputs/week7_r06_maize/week7_r06_and_maize_report.json`):

| Akış Motoru | Ortalama Güvensiz Alan Oranı (`R06 > 0.40`) | `R06` Tetik Sayısı | Ham Tüm-Maske `MAE [%]` | İkili `B3` `WLS MAE [%]` | `PR #6` Sürekli (`soft`) `WLS MAE [%]` | **`R06` B+C Birleşik `MAE [%]`** | Hata Değişimi (`Ham -> R06`) |
|---|---|---|---|---|---|---|---|
| **`method_a_tvl1`** *(Yöntem A)* | **`0.4455`** | **`8 / 8`** | `%25.11` | `%29.94` | `%27.53` | **`%13.80`** | **`-%45.04` (Belirgin İyileşme)** |
| **`baseline_farneback_full`** *(Tam Farnebäck)* | `0.3678` | `0 / 8` | `%64.21` | `%180.09` | `%181.41` | `%89.04` | `+%38.66` *(Yerel pencere sızıntısı)* |
| **`method_b_r03_dis`** *(R03 DIS)* | `0.2435` | `0 / 8` | `%45.05` | `%174.52` | `%177.71` | `%84.99` | `+%88.66` *(Yama yayılımı sızıntısı)* |

- **Şeffaf Mühendislik Bulgusu:** `TV-L1` motorunda ileri-geri örtüşme haritası güvensiz alanı doğru biçimde `%44.55 > %40` olarak tespit etmiş, `PR #6` `soft` güveni ikili `B3`'e göre hatayı düşürmüş (`%29.94 -> %27.53`) ve `R06` B+C Planı (`Yaprak Ucu/Üst Lob + IQR Budanmış Medyan`) toplam diverjans hatasını **`%25.11 -> %13.80` (`-%45.04`)** seviyesine indirmiştir. Buna karşın `Farnebäck` ve `DIS` motorları aşırı zıt-yönlü kaymada üst lobun hızını güvenilir sanılan kenar piksellerine sızdırdığı (`unreliable_fraction < 0.40`) için tüm-yaprak `WLS` düzlem uydurması sapmıştır; bu bulgu yoğun örtüşmede neden `TV-L1 + R06` birleşiminin seçilmesi gerektiğini doğrudan kanıtlamaktadır.

---

## 3. Gerçek Ayrılmış `Aberystwyth test` Yapraklarında 4 Basamaklı Adil Bileşen Merdiveni

Ahmet Eren Aktaş'ın Hafta 6 raporundaki 7. hafta önerisi doğrultusunda aynı 4 bileşen basamağı (`Ham -> +Işık Norm -> +Parlama Giderme -> +Ön-Hizalama & B3 Tam`) birleşik eğilme + gama (`0.82 / 1.24`) + speküler parlama altındaki **`12` gerçek `Aberystwyth test` yaprağı** çiftinde (`seed = 42`, `%95` Bootstrap GA) koşturulmuştur:

| Yapılandırma | Birleşik `EPE [px]` (`<= 1.25`, `%95 GA`) | Diverjans `MAE [%]` (`%95 GA`) | `F02` Kabul |
|---|---|---|---|
| `Farnebäck` — Basamak 0 (Ham) | `5.7512` `[5.309, 6.205]` | `%59.55` `[47.70, 68.79]` | `False` |
| `Farnebäck` — Basamak 1 (+Işık Norm) | `2.0937` `[1.831, 2.340]` | `%16.24` `[10.40, 21.90]` | `False` |
| **`Farnebäck` — Basamak 3 (+Ön-Hiz. & B3 Tam)** | **`0.5106`** `[0.464, 0.551]` | **`%3.95`** `[3.04, 4.99]` | **`True`** |
| `TV-L1` — Basamak 0 (Ham) | `17.9391` `[17.094, 18.795]` | `%161.57` `[104.84, 228.47]` | `False` |
| `TV-L1` — Basamak 1 (+Işık Norm) | `4.0364` `[3.337, 4.760]` | `%38.76` `[23.71, 53.29]` | `False` |
| **`TV-L1` — Basamak 3 (+Ön-Hiz. & B3 Tam)** | **`0.5765`** `[0.514, 0.637]` | **`%5.05`** `[3.07, 7.36]` | **`True`** |
| `R03 DIS` — Basamak 0 (Ön-Hiz. Kapalı) | `0.5179` `[0.454, 0.592]` | `%6.97` `[4.74, 9.86]` | `True` |
| **`R03 DIS` — Basamak 3 (Tam + B3)** | **`0.2254`** `[0.208, 0.243]` | **`%3.97`** `[2.80, 5.31]` | **`True`** |

- **Ana Bulgu:** Gerçek yapraklarda da Ahmet Eren'in sentetik merdiven bulgusu doğrulanmıştır: `TV-L1` tek başına (`Ham EPE = 17.94 px`) gama ve büyük harekete kırılgan iken `M01` ışık normalizasyonu + maske ön-hizalama eklendiğinde hatasını **`%96.8`** düşürerek **`0.5765 px`** seviyesine inmektedir; `R03 DIS` tam yapılandırma ise **`0.2254 px`** (`MAE = %3.97`) ile en düşük birleşik hatayı vermiştir.

---

## 4. Kanopi Doygunluğu Kurtarma (`komatsuna_p03`) ve Gerçek Zenodo `10991581` Mısır Doğrulaması (`F04 / R04`)

### 4.1 `komatsuna_p03` Saksı/Kanopi Doygunluğu Kurtarma (`R06`)
| Bölme & Bitki | Geç/Erken Kontrol Büyüme Oranı (`< 0.55` Plato) | Hafta 6 (`R06` Öncesi) `F1` / Kazanç | **Hafta 7 (`R06` Sonrası) `F1` / Kazanç** | Kontrol Yanlış Alarmı |
|---|---|---|---|---|
| **`DEV` (`komatsuna_p03`)** | **`0.4718` (Plato Tespit Edildi)** | `F1 = 0.0625` / `0.0 sa` (Alarm yok) | **`F1 = 0.8158` (`R = 1.000`) / `+64.0 saat`** | `5` *(Doygun kontrol sınırı — şeffaf raporlandı)* |
| **`VAL` (`komatsuna_p02`)** | `0.5545` (Normal) | `F1 = 0.9667` / `+104.0 sa` | **`F1 = 0.9667` / `+104.0 saat`** | **`0`** |
| **`TEST` (`komatsuna_p01`)** | `0.6931` (Normal) | `F1 = 0.9508` / `+56.0 sa` | **`F1 = 0.9508` / `+56.0 saat`** | **`0`** |

### 4.2 Gerçek Zenodo `10991581` Yan-Görünüm Mısır Kuraklık Serisi (`10` Gün, $\Delta t = 24\text{ sa}$, $\gamma = 0$)
Sinan Kabak'ın `PR #5` `src/m03/stres.py` (`gunluk_buyume_hizi`, `stres_alarmi`, `renk_alarmi`) modülü ile Ahmed Taha'nın `M01` `segment_ngb_maize_roi` ve `compute_sideview_leaf_droop_series(..., camera_mode="NGB", compute_optical_flow_droop=True)` hattı aynı gerçek mısır verisinde çapraz doğrulanmıştır:

| Gerçek Mısır Çifti (`Trial001`, `10` Gün) | `10` Günlük Alan Büyümesi (`Kurak / Kontrol`) | Dikey Boy Uzaması (`Kurak / Kontrol`) | Yan Sarkma $v_{\text{yan}}$ (`Kurak / Kontrol`) | `DIS` Akış Yan Sarkması | `M03` Büyüme Alarmı | `M03` Canlılık/Renk Alarmı | **Erken Tespit Kazancı ($\ge 24\text{ sa}$)** |
|---|---|---|---|---|---|---|---|
| **`TEST` Merkez Çift (`p02_drought` vs `p03_control`)** | `2.756x` vs **`3.109x`** | `+0.474` vs **`+0.668 px/sa`** | `-0.094` vs `-0.267 px/sa` *(Kurakta `+0.173 px/sa` sarkma farkı)* | `-0.041` vs `-0.164 px/sa` | **Gün 3 (`2020-10-17`)** | Gün 9 (`2020-10-23`) | **`+6 gün (+144.0 saat)` — Geçti (`True`)** |
| **Kenar Kadraj Sınır Çifti (`p04_drought` vs `p01_control`)** | `2.475x` vs **`4.203x`** | `+0.480` vs **`+0.530 px/sa`** | **`+0.179`** vs `+0.005 px/sa` (**`36x`** sarkma) | **`+0.233`** vs `+0.019 px/sa` | **Gün 2 (`2020-10-16`)** | Yok *(Gün 9'a kadar)* | **`>= +7 gün (+168.0 saat)` — Geçti (`True`)** |

*(Şeffaflık Notu: NGB kamerada kırmızı kanal NIR taşıdığı için standart RGB `ExG = 2G - R - B` filtresi kullanan `run_plant_mvp_sequence(..., modality="RGB")` çağrısı NGB kareleri `< %1` yeşil alan diyerek `M01` fail-safe ile güvenle atlamış, gerçek NGB analizi `segment_ngb_maize_roi` + `compute_sideview_leaf_droop_series(..., camera_mode="NGB")` üzerinden eksiksiz doğrulanmıştır.)*

---

## 5. Haftalık Mühendislik Savunması: 4 Temel Soru (Bölüm 8.3 — 7. Hafta)

1. **Çözülen Teknik Problem:** (a) `plantvision.unl.edu/dataset` 404 engeli nedeniyle Hafta 6'da sentetik yan görünümle bırakılan mısır sarkma analizinin gerçek Zenodo `10991581` NGB yan-görünüm mısır kuraklık serisine taşınması; (b) `PR #5` (`m03.stres`) ve `PR #6` (`m02 soft` güven & bileşen merdiveni) entegrasyonlarının gerçek veride çapraz doğrulanması ve `R06` yoğun örtüşme / kanopi doygunluğu mekanizmasının kurulması.
2. **Tasarım Kararı ve Gerekçesi:** (a) 17 GB arşivi indirmek yerine `HTTP-Range` ile günde 8 seyrek duraktan bellek içi şerit panorama + `R05` üst lamba rafı faz korelasyonu ve sabit fiziksel `NDVI_NGB >= 0.22` eşiği seçilerek 18 Ekim akşam oturumu ışık kaymasının Otsu'yu bozması önlendi; (b) Yoğun örtüşmede (`> %40`) `R06` B-Planı (üst katman/yaprak ucu `C^2` ağırlıklı WLS) + C-Planı (`IQR` budanmış medyan) kuruldu.
3. **Doğrulama Kanıtı:** `tests/test_week7_r06_and_maize.py` (`4/4` test geçti); gerçek Zenodo `10991581` mısır test çiftinde büyüme alarmı renk canlılığı düşüşünden **`+6 gün (+144.0 saat >= 24 sa)` önce** tetiklendi; `TV-L1` yoğun örtüşme hatası `R06` ile **`-%45.04`** (`%25.11 -> %13.80`) azaldı; `komatsuna_p03` doygun kanopi `F1` skoru `0.0625 -> 0.8158` (`+64.0 sa` erken tespit) düzeyine yükseldi; gerçek `Aberystwyth test` yaprak bileşen merdiveninde `Farnebäck` (`0.5106 px`), `TV-L1` (`0.5765 px`) ve `R03 DIS` (`0.2254 px`) tam yapılandırmaları `F02` kapısını geçti.
4. **Gelecek Haftanın (8. Hafta) Teknik Riski ve Hazır B-Planı:** 8. haftada 4 farklı uluslararası veri grubunun (`Aberystwyth RGB`, `KOMATSUNA 4B RGB-D`, `OPPD + Zenodo 10991581 Mısır`, `ChronoRoot 2.0 NIR`) tek bir sıfır-ayar çapraz genelleme testinde birleştirilmesinde, özellikle `ChronoRoot 2.0` (`2464x3280`) arkadan aydınlatmalı agar Petri plakalarında standart Otsu'nun tüm parlak agar jelini (`%65.6`) yaprak sanması en yüksek teknik risktir. **Hazır B-Planı:** `M01` `segment_plant_roi(..., modality="NIR")` içine arkadan aydınlatmalı agar plakası polarite tespiti (`fg_ratio > 0.45`) + yerel arka plan zarfı çıkarması (`local_bg - gray`) eklenecektir.
