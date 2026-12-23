# Hafta 9 Mühendislik Teslimatı: Giydirilmiş Etkileşimli PC GUI v2, Uçtan Uca Tkinter Çizim Ölçümü, 8-Senaryolu Stres Bataryası ve Eşzamanlı `F01–F05 / Q01–Q02` Kabul Doğrulaması

**Proje Adı:** Zaman-Atlamalı (Time-Lapse) Görüntü Dizilerinde Elastik Optik Akış ve Kinematik Alan Analizi ile 4B Bitki Büyüme Dinamiği ve Erken Stres Tespiti  
**Proje Ekibi:** Ahmed Taha Özpınar (`M01` Veri Hattı & Ön-İşleme, Çapraz Doğrulama, Deney Çatısı & `F05` CLI-GUI Entegrasyonu), Ahmet Eren Aktaş (`M02`), Sinan Kabak (`M03–M04`)  
**Teslimat Kapsamı:** Rapor Bölüm 1.2 (`Q5`), Bölüm 3.1 (`F01–F05`, `Q01–Q02`), Bölüm 4.1 (`M01–M04` Fail-Safe), Bölüm 5.3 (`03. Sistem`, `04. Dayanıklılık`, `05. Kabul Testi`) ve Bölüm 8.2–8.3 (**8–9. Hafta Kilometre Taşı — 9. Hafta Tamamlayıcı İterasyonu**)

---

## 1. Giydirilmiş Etkileşimli Masaüstü Analiz Arayüzü (`PC GUI v2`) ve 4-Grup Mimari Uyumu

8. haftada temeli kurulan `Tkinter` masaüstü oturumu, 9. haftada **4 uluslararası benchmark grubunun tamamını (`6` hazır seri; gerçek `NGB` yan-görünüm mısır ve `ChronoRoot 2.0 NIR` dahil)** ve **3 akış motorunu (`Farnebäck`, `TV-L1`, `R03 DIS`)** sıfır dış kurulumla tek pencerede yöneten giydirilmiş **PC GUI v2** (`src/verification/week9_pc_gui_and_acceptance.py`, `scripts/launch_week9_pc_gui.py`) düzeyine yükseltilmiştir:

```mermaid
flowchart LR
    G4["4 Uluslararası Veri Grubu (6 Hazır Seri)<br/>Aberystwyth RGB | KOMATSUNA 4B | OPPD + Gerçek NGB Mısır | ChronoRoot NIR"] --> M01["M01 Otomatik Profil & Hata Yalıtımı<br/>(ExG / NGB / NIR Bypass + Aşırı Pozlama / Bulanıklık / Bozuk Kare Yalıtımı)"]
    M01 --> M02["M02 3-Motor Seçici<br/>(Baseline Farnebäck | Yöntem A TV-L1 | Yöntem B R03 DIS)"]
    M02 --> M03["M03 4B Kinematik & Denklem 3 Stres<br/>(4B Diverjans, B-Spline Green, Çift-Eksenli Φ_stres(t))"]
    M03 --> SESS["DesktopAnalysisSession (ExperimentReporterBase)<br/>Önbellekli 4-Panel + NaN/Inf Güvenlik Duvarı + Tek Kanonik Raporlayıcı"]
    SESS -->|"Bit-Bit Aynı SHA-256 (seed=42)"| CLI["CLI Kabul & Stres Koşucusu<br/>(JSON / CSV / PNG)"]
    SESS -->|"Bit-Bit Aynı SHA-256 (seed=42)"| GUI["Giydirilmiş Tkinter PC GUI v2 (ttk.Notebook)<br/>Sekme 1: 4-Panel + Play/Pause | Sekme 2: 3-Motor & Atlanan Kare Tablosu"]
```

### 8. Hafta Arayüzüne Göre Kapatılan Eksikler ve Yenilikler
1. **Gerçek 3-Motor Desteği (`r03_dis` Dahil):** 8. haftada yalnızca önizleme amacıyla kullanılan `R03 DIS` motoru `run_plant_mvp_sequence(..., flow_method="r03_dis")` içine birinci sınıf motor olarak entegre edilmiş; `Farnebäck`, `TV-L1` ve `R03 DIS` için hem CLI hem GUI çıktılarında `%100 SHA-256` eşliği sağlanmıştır.
2. **4 Benchmark Grubunun Tamamında Otomatik Modalite Profili:** `_resolve_sequence_profile` ve `M01Config.camera_mode="ngb"` yönlendirmesiyle gerçek `Zenodo 10991581` `NGB` (`R=NIR, G, B`) yan-görünüm mısır serisi (`9` geçerli adım) ve `ChronoRoot 2.0` arkadan aydınlatmalı `NIR` agar plakası (`max_input_dim=656`, `min_plant_area_ratio=0.001`) arayüzde tek tıkla sıfır ayar değişikliğiyle çalışır hale getirilmiştir.
3. **Denklem 3 Çift-Eksenli Büyüme + Erken Stres Paneli (`Φ_stres(t)`):** 4-panelli gösterge paneli; sol üstte B-spline Green konturlu ROI ve `WARN_LOW_CONFIDENCE` güven rozeti, sağ üstte ok ölçekli akış vektörleri, sol altta dikey `TURBO` renk barlı 4B diverjans haritası, sağ altta ise sol eksende büyüme eğrisi (`div4d`), sağ eksende eş-zamanlı kontrol serisine göre hesaplanan `Φ_stres(t)` erken stres skoru (`1.65` kırmızı kesikli alarm çizgisi ve `>= 6 sa` gece boşluğu gri şeridi) gösterecek biçimde giydirilmiştir.
4. **2 Sekmeli `ttk.Notebook` ve Sıfır-Bağımlılıklı `PPM P6` Geri Dönüşü:** Sekme 1 canlı 4-panel + Play/Pause animasyonu + `←/→/Space` klavye kısayolları + canlı `Önbellek / Tk Çizim ms` rozeti sunar; Sekme 2 aynı seri üzerinde 3 motorun canlı karşılaştırma tablosunu (`Treeview`) ve atlanan karelerin (`skipped_steps`) şeffaf hata kodlarını gösterir. `Pillow` kurulu olmayan sistemlerde saf standart kütüphane `PPM P6` görüntü aktarıcısı (`stdlib_PPM_P6`) otomatik devreye girer.

---

## 2. `F05` 3-Motor & 4-Grup `%100 SHA-256` Eşliği ve Uçtan Uca `Tkinter` Çizim Süresi Ölçümü

### 2.1 Üç Akış Motorunda Canlı Karşılaştırma ve `CLI == GUI` `%100 SHA-256` Eşliği (`komatsuna_p01`, `seed = 42`)

Ayrılmış `KOMATSUNA test` serisi (`komatsuna_p01`, `51` geçerli 4B adım, `8` bebek-fide adımı şeffaf atlandı) üzerinde 3 motorun tamamı hem CLI hem GUI oturumundan koşturulmuş ve kanonik JSON/CSV çıktılarının bit-bit özdeş olduğu doğrulanmıştır (`outputs/week9_gui_acceptance/week9_multi_engine_comparison.csv`):

| Akış Motoru | Rol | Geçerli / Atlanan | Ort. 4B Div. `[sa^-1]` | `24 sa` Eş-Faz Div. `[sa^-1]` | Green Uyumu (`>= %95`) | Güvenilir Piksel | Tepe `Φ_stres` | `CLI == GUI` JSON `SHA-256` | `CLI == GUI` CSV `SHA-256` |
|---|---|---|---|---|---|---|---|---|---|
| **`farneback`** | Baseline | `51 / 8` | `+0.015022` | `+0.009590` | **`%99.12`** | `%72.5` | `0.7858` | `6d363148...` (**`%100`**) | `52b81d92...` (**`%100`**) |
| **`tvl1`** | Yöntem A | `51 / 8` | `+0.014338` | `+0.010882` | **`%99.35`** | `%41.5` | `1.3543` | `ba326441...` (**`%100`**) | `2ac344b5...` (**`%100`**) |
| **`r03_dis`** | Yöntem B / R03 | `51 / 8` | `+0.014498` | `+0.010267` | **`%99.37`** | `%74.0` | `0.7954` | `e0c87749...` (**`%100`**) | `6def897b...` (**`%100`**) |

> **Regresyon Kanıtı:** `Yöntem A (TV-L1)` için üretilen JSON (`ba326441f50f18f3bd85066d0928faae331458f7aca6b0ae734988e4d04a8d2b`) ve CSV (`2ac344b5b1f9b7f28ea3866de56c2708d25cd038ab202e63cc18054988a5e773`) özetleri, **8. hafta raporundaki değerlerle bit-bit özdeştir** (`< 768 px` verilerde sıfır sapma).

### 2.2 Dört Uluslararası Benchmark Grubunda Hazır Seri `CLI == GUI SHA-256` Doğrulaması

| Hazır Seri (`Preset`) | Otomatik `M01` Profili | Geçerli / Atlanan | Önbellekli Kare | Green Uyumu | Tepe `Φ_stres` | `CLI == GUI SHA-256` |
|---|---|---|---|---|---|---|
| `Grup1_Aberystwyth_RGB` (`pot_11`) | `RGB (Standart)` | `4 / 4` | `4` | **`%96.47`** | `0.4284` | `18687f1f...` (**`%100`**) |
| `Grup2_KOMATSUNA_4D_Drought` (`p01` kuraklık vs kontrol) | `4B RGB-D (Kinect)` | `51 / 8` | `40` | **`%99.02`** | **`3.2645`** *(> 1.65 alarm)* | `c7eb31a1...` (**`%100`**) |
| `Grup3_Maize_NGB_Real` (`p02` vs `p03`) | `NGB Yan-Görünüm (R=NIR)` | `9 / 0` | `8` | **`%98.49`** | `0.4750` | `6a23fb8a...` (**`%100`**) |
| `Grup3_OPPD_Drought` (`G2 c65f17ed`) | `RGB (Standart)` | `8 / 1` | `8` | **`%98.85`** | `1.5265` | `6a34f46c...` (**`%100`**) |
| `Grup4_ChronoRoot_NIR` (`rpi15 cam2`) | `ChronoRoot NIR (ExG Bypass)` | `2 / 0` | `2` | **`%99.12`** | `1.0000` | `72a99bf5...` (**`%100`**) |

### 2.3 8. Hafta Dürüstlük Notunun Kapatılması: Önbellek Erişimi vs. Uçtan Uca `Tkinter` Widget Çizim Süresi

8. haftada ölçülen `p95 = 0.032 ms` değerinin yalnızca bellek içi önbellekten panel getirme süresi olduğu açıkça belirtilmişti. 9. haftada `benchmark_tkinter_end_to_end_render_latency` ile gerçek bir `tk.Tk()` penceresi üzerinde `40` önbellekli kare arasında `80` kez geçiş yapılıp (`get_frame_view` -> `PhotoImage` dönüşümü -> `Label.configure(image=...)` -> `root.update_idletasks()`) **gerçek uçtan uca ekrana çizim gecikmesi** ölçülmüştür:

| Ölçüm Katmanı (`40` Kare, `80` Geçiş) | Arka Uç | Ortalama `[ms]` | **`p95 [ms]`** | Maksimum `[ms]` | `F05` Hedefi (`<= 200 ms`) |
|---|---|---|---|---|---|
| Yalnızca Önbellek Erişimi (`get_frame_view`) | NumPy RGB Önbellek | `0.0746` | **`0.0973`** | `0.1104` | GEÇTİ (`~2055x` altında) |
| **Uçtan Uca `Tkinter` Widget Yeniden Çizimi** | **`PIL.ImageTk`** *(Varsayılan)* | `17.71` | **`20.20`** | `20.75` | **GEÇTİ (`~10x` altında)** |
| **Uçtan Uca `Tkinter` Widget Yeniden Çizimi** | **`stdlib_PPM_P6`** *(Pillow'suz)* | `24.96` | **`27.12`** | `40.57` | **GEÇTİ (`~7.4x` altında)** |

---

## 3. `M01` Dizi-İçi Hata Yalıtımı, Yetim Maske Düzeltmesi, 8-Senaryolu Stres Bataryası (`Q02`) ve Ekip `M01–M04` Entegrasyonu

### 3.1 `write_standard_plant_sequence` Yetim Maske (`mask_0006.png`) Kök Neden Keşfi ve Düzeltmesi
9. hafta kabul koşusunda `Aberystwyth test` `mIoU` değerinin beklenmedik biçimde `0.8971`'e düştüğü saptanmış ve kök neden araştırıldığında, `src/m01/schema.py` içindeki `write_standard_plant_sequence` fonksiyonunun hedef klasördeki eski `rgb_*.png / depth_*.png / mask_*.png` dosyalarını temizlemeden üzerine yazdığı bulunmuştur. Eski 7-karelik (`30.11.2026`) dönüştürmeden kalan akşam saatli `mask_0006.png` dosyası, yeni 9-karelik (`10.12.2026`) dönüştürmedeki sabah saatli `rgb_0006.png` karesiyle yanlış eşleşmişti. Eski kare/maske dosyalarını yazım öncesinde temizleyen düzeltme eklendikten ve `aberystwyth` dönüştürmesi yinelendikten sonra `Aberystwyth` `F01` başarımı gerçek değerine dönmüştür (`dev = 0.9419`, `val = 0.9507`, **`test = 0.9364`**; birleşik `test mIoU = 0.9306 >= 0.92`) ve bu hata için `test_write_standard_plant_sequence_removes_stale_files` regresyon testi kalıcı olarak eklenmiştir.

### 3.2 Sekiz Senaryolu Beklenmedik / Bozuk Girdi Stres Bataryası (`Q02` — `8/8 GEÇTİ`, `0` Çökme)

`src/m01/depth_anchoring.py` (`run_m01_timeseries(..., isolate_corrupt_frames=True)`) ve `src/m01/preprocessing.py` (LED aşırı pozlama reddi + Laplacian odak bulanıklığı tanısı) güçlendirmeleri, 8 saldırgan/beklenmedik girdi senaryosunda (`run_unexpected_input_stress_battery`) sınanmıştır:

| Kod | Beklenmedik / Bozuk Girdi Senaryosu | Beklenen Fail-Safe Davranışı | Ölçülen Sonuç | Çökme | Durum |
|---|---|---|---|---|---|
| **`S1`** | `timestamps.csv` eksik / geçersiz klasör | `ERR_INVALID_DIRECTORY` + `error_dump.json` | `ERR_INVALID_DIRECTORY`, `0` adım | `0` | **GEÇTİ** |
| **`S2`** | Dizi ortasında `0`-bayt ve rastgele bozuk PNG | Seriyi çökertmeden `ERR_CORRUPT_INPUT` ile yalıtma | `1` geçerli adım korundu, `4` bozuk çift atlandı | `0` | **GEÇTİ** |
| **`S3`** | Gece karanlık (`I < 12`) + LED aşırı pozlama (`255`) | `ERR_INVALID_FRAME` ile her iki uç ışık hatasını reddetme | `4` hatalı adım şeffaf atlandı | `0` | **GEÇTİ** |
| **`S4`** | `6 sa` eksik veri boşluğu + karışık zaman damgası | Kronolojik sıralama + `>= 6 sa` boşluk tespiti + `24 sa` eş-faz | `3` geçerli adım, `2` adet `24 sa` eş-faz çifti, `2` atlama | `0` | **GEÇTİ** |
| **`S5`** | Dizi ortasında farklı çözünürlüklü kare (`320x240`) | `ERR_RESOLUTION_MISMATCH` ile yalıtıp diziyi sürdürme | `2` geçerli adım korundu, `2` uyumsuz çift atlandı | `0` | **GEÇTİ** |
| **`S6`** | Kare olmayan `RGB-D` (`144x208`) + derinlik boyut farkı & `0` delikleri | En-boy uyarlama + `ADR-03` derinlik delik onarımı | `3` geçerli 4B adım, `0` hata | `0` | **GEÇTİ** |
| **`S7`** | Kamera odak kayması (Gauss bulanıklık) + toprakta yosun | `Tip-2` yosun reddi + `blur_warning=True` tanısı | `moss_rejected=True`, `Laplacian var = 1.072 < 12.0` | `0` | **GEÇTİ** |
| **`S8`** | `NaN / Inf` zehirli metrik yükü (`M04` Güvenlik Duvarı) | `ERR_CORRUPT_INPUT` + `error_dump.json` dökümü | `ERR_CORRUPT_INPUT`, güvenli döküm yazıldı | `0` | **GEÇTİ** |

### 3.3 Ekip `M01–M04` Sözleşme Entegrasyon Duman Testi (`6/6 GEÇTİ`)
Ekip arkadaşlarının dosyalarına (`src/m02/`, `src/m03/`, `src/m04/base.py`) **hiçbir değişiklik yapmadan**, tüm modüller arasındaki resmi sözleşme zinciri (`M01Output -> M02Output -> M03Output -> ExperimentReporterBase`) canlı sınanmıştır:
- **`M01` (Ahmed Taha Özpınar):** Sonlu maske ve normalize RGB çıktısı (`m01_valid_and_finite = True`).
- **`M02` (Ahmet Eren Aktaş):** `FarnebackFlowEngine`, `TVL1FlowEngine` (`soft` güven haritası) ve `measure_motion_and_select_step` (`ADR-02` seçilen adım `k = 2`) sözleşmeleri tam uyumlu (`True`).
- **`M03` (Sinan Kabak):** `KinematicAnalyzer` (`mean_growth_rate = +0.048788`) ve `stres.py` kuraklık serisi (büyüme alarmı **3. gün** < renk alarmı **5. gün**) tam uyumlu (`True`).
- **`M04` (Sinan Kabak sözleşmesi / Ahmed Taha Özpınar PC GUI v2 oturumu):** `ExperimentReporterBase` tam uyumlu (`True`).

---

## 4. `F01–F05` ve `Q01–Q02` Eşzamanlı Kabul Testi Matrisi (`7/7 GEÇTİ`)

Aşağıdaki tablo, Rapor Bölüm 3.1'deki tüm işlevsel (`F01–F05`) ve kalite (`Q01–Q02`) gereksinimlerinin **yalnızca ayrılmış `test` bölmeleri üzerinde (`seed = 42`) eşzamanlı olarak** sağlandığını özetler (`outputs/week9_gui_acceptance/week9_f01_q02_acceptance_matrix.csv` & `week9_acceptance_and_gui_report.json`):

| Kod | Gereksinim | Hedef Eşik | Ölçülen Doğrulanmış Sonuç (`test`, `seed = 42`) | Durum | Şeffaf Sınır Notu |
|---|---|---|---|---|---|
| **`F01`** | Arka Plan İzolasyonu & Işık Normalizasyonu | `mIoU >= 0.92`; gama sapması `<= %5.0` | Birleşik `test mIoU = 0.9306` (`Aberystwyth = 0.9364`, `KOMATSUNA = 0.9133`); gama sapması **`%0.178`** | **GEÇTİ** | `komatsuna_p01` sol kenar yeşil boru (`0.9133`) test sızıntısı yapmamak için değiştirilmeden raporlandı. |
| **`F02`** | Yoğun Elastik Optik Akış & 4B Sahne Akışı | Saf `EPE <= 0.20 px` (`>= %75` düşüş); Birleşik `<= 1.25 px` | `TV-L1`: Saf **`0.1424 px`** (`-%94.0`), Birleşik **`0.4725 px`** \| `R03 DIS`: Saf **`0.0895 px`**, Birleşik **`0.2044 px`** | **GEÇTİ** | GPU'suz CPU ortamında hem Yöntem A (`TV-L1`) hem Yöntem B / R03 (`DIS`) eşzamanlı geçti. |
| **`F03`** | Kinematik Diverjans & Poligonal Green Uyumu | Div `MAE <= %5.0`; Green `>= %95.0` | `TV-L1 MAE = %0.45`, `DIS MAE = %0.69`; 4-Grup Green: **`%97.94` / `%99.35` / `%98.61` / `%99.10`** | **GEÇTİ** | `ChronoRoot rpi7_cam3` düşük alanlı (`< %0.1`) `2` adım `M01` fail-safe ile şeffaf atlandı. |
| **`F04`** | Sirkadiyen Anomali & Erken Stres Tespiti | Renkten `>= 24 sa` erken; `F1 >= 0.88` | `KOMATSUNA test`: **`+56.0 sa` (`F1 = 0.9508`)** \| Gerçek Mısır `test`: **`+144.0 sa (+6 gün)`** | **GEÇTİ** | `komatsuna_p03` geç evre saksı doygunluğu (`W7 R06 F1 = 0.8158`, `5` kontrol uyarısı) şeffaf raporlu. |
| **`F05`** | PC GUI & CLI Tekrarlanabilirliği | `SHA-256 = %100`; geçiş `p95 <= 200 ms` | 3-Motor & 4-Grup **`%100 SHA-256`**; Önbellek `p95 = 0.097 ms`; **Uçtan Uca Tk Çizim `p95 = 20.20 ms`** (`PPM P6: 27.12 ms`) | **GEÇTİ** | Hem `PIL.ImageTk` hem Pillow'suz `stdlib_PPM_P6` arka uçları gerçek `Tk` penceresinde ölçüldü. |
| **`Q01`** | `1024×1024` HD İşlem Süresi Kısıtı | `p95 <= 1.80 sn/çift` (`M01+M02+M03`) | `Farnebäck: 1.224 sn`; **`TV-L1: 1.201 sn`**; **`R03 DIS: 1.246 sn`** (`Intel Core i7-13700HX`, Windows 11) | **GEÇTİ** | `>= 768 px` HD karelerde LUT + `0.5x` piramit hızlandırması `< 768 px` verileri bit-bit korur. |
| **`Q02`** | Hata Dayanıklılığı & Beklenmedik Girdi | `0` çökme; yapılandırılmış hata kodu | **`8/8` stres senaryosu (`0` çökme)**; Ekip `M01–M04` duman **`6/6 GEÇTİ`** | **GEÇTİ** | Dizi ortası bozuk PNG, LED parlaması ve çözünürlük uyuşmazlığı seriyi kesmeden yalıtılır. |

### Üretilen Hafta 9 Görsel ve Veri Kanıtları (`outputs/week9_gui_acceptance/`)
- `week9_pc_gui_v2_dressed_dashboard.png`: `KOMATSUNA 4B` kuraklık serisinde B-spline Green konturu, akış vektörleri, dikey renk barlı 4B diverjans ve `Φ_stres(t) = 3.26 > 1.65` alarm yükselişini gösteren giydirilmiş 4-panel ekranı.
- `week9_acceptance_and_latency_summary.png`: `F01–F05 & Q01–Q02` kabul matrisi, önbellek vs uçtan uca `Tkinter` çizim (`PIL` & `PPM P6`), `1024×1024` `Q01` gecikmesi ve 3-motor karşılaştırma özet grafiği.
- `week9_acceptance_and_gui_report.json`, `week9_f01_q02_acceptance_matrix.csv`, `week9_multi_engine_comparison.csv`: Makine okunabilir tam kabul ve stres testi kanıtları.

---

## 5. Haftalık Mühendislik Savunması: 4 Temel Soru (Bölüm 8.3 — 9. Hafta)

1. **Çözülen Teknik Problem:** (a) 8. hafta masaüstü arayüzünün 4 uluslararası benchmark grubu (`NGB` mısır ve `ChronoRoot NIR` dahil) ve 3 akış motoru (`Farnebäck`, `TV-L1`, `R03 DIS`) ile tam uyumlu giydirilmiş `PC GUI v2` sürümüne taşınması ve gerçek uçtan uca `Tkinter` pencere çizim gecikmesinin ölçülmesi; (b) `write_standard_plant_sequence` içindeki yetim `mask_0006.png` hatasının kök nedeninin bulunup çözülmesi; (c) dizi ortasındaki bozuk/aşırı pozlanmış/farklı çözünürlüklü karelerin seriyi çökertmeden yalıtılması ve tüm `F01–F05 / Q01–Q02` kabul eşiklerinin eşzamanlı doğrulanması.
2. **Tasarım Kararı ve Gerekçesi:** (a) `>= 768 px` HD karelerde `uint8` 256-girişli LUT ve `0.5x` piramit hızlandırması yalnızca yüksek çözünürlük dalına izole edilerek `Q01 <= 1.80 sn` kısıtı Windows arka plan güç tasarrufu altında bile sağlanırken (`1.20–1.25 sn`), tüm `< 768 px` benchmark çıktıları bit-bit korundu; (b) `Tkinter` arayüzüne `PIL.ImageTk` yanında sıfır-bağımlılıklı `stdlib_PPM_P6` geri dönüşü eklenerek savunma bilgisayarında kütüphane eksikliği riski sıfırlandı; (c) `run_m01_timeseries` çift-bazlı `isolate_corrupt_frames=True` yalıtımına alınırken geriye dönük test uyumu için `PlantSequenceLoader.iter_pairs()` sözleşmesi değiştirilmedi.
3. **Doğrulama Kanıtı:** `scripts/evaluate_week9_acceptance_and_stress.py` koşusunda `7/7` (`F01–F05`, `Q01–Q02`) kabul kapısının tamamı geçti (`all_gates_passed = true`); 3 motor ve 4 benchmark grubunda `%100 CLI == GUI SHA-256` eşliği, `PIL p95 = 20.20 ms` / `PPM P6 p95 = 27.12 ms <= 200 ms` uçtan uca `Tkinter` çizim süresi, `8/8` stres senaryosunda `0` çökme, `6/6` ekip `M01–M04` sözleşme duman testi, `launch_week8_pc_gui.py --headless-smoke` & `launch_week9_pc_gui.py --headless-smoke` (`EXIT=0`) ve tüm depoda **`118/118 passed`** (`pytest`) doğrulandı.
4. **Gelecek Haftanın (10. Hafta Final Teslimi ve Canlı Savunma) Teknik Riski ve Hazır B-Planı:** 10. haftada tüm ekip (`Ahmed Taha Özpınar`, `Ahmet Eren Aktaş`, `Sinan Kabak`) katkılarının `12–18` sayfalık **Birleştirilmiş Final Teknik Raporu**'nda tutarlı biçimde birleştirilmesi ve jüri karşısında canlı `PC GUI v2` demosunun donanım/bağımlılık aksaklığı olmadan sunulması en kritik risktir. **Hazır B-Planı:** (1) Tüm `F01–Q02` kanıtları, 4-grup grafikleri ve `PC GUI v2` hazır serileri tek komutla (`scripts/launch_week9_pc_gui.py`) açılabilir ve `Pillow` yoksa `stdlib_PPM_P6` ile çalışır; (2) canlı sunumda beklenmedik bozuk bir klasör verilirse `S1–S8` fail-safe katmanı `0` çökmeyle `error_dump.json` ve uyarı diyaloğu gösterir; (3) canlı akış gecikmesi riskine karşı önceden doğrulanmış `outputs/week9_gui_acceptance/` görsel ve CSV/JSON kanıt paketi hazırdır.
