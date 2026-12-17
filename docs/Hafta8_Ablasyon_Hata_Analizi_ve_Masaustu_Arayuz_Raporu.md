# Hafta 8 Mühendislik Teslimatı: Tablo 6.2 Ablation Study (`EXP-0`, `ABL-1..4`), 4 Veri Grubu Çapraz Genelleme, `Tip-1..4` Hata Analizi ve `F05` Masaüstü Analiz Arayüzü (PC GUI)

**Proje Adı:** Zaman-Atlamalı (Time-Lapse) Görüntü Dizilerinde Elastik Optik Akış ve Kinematik Alan Analizi ile 4B Bitki Büyüme Dinamiği ve Erken Stres Tespiti  
**Proje Ekibi:** Ahmed Taha Özpınar (`M01` & Çapraz Doğrulama / Ablasyon & `F05` CLI-GUI Köprüsü), Ahmet Eren Aktaş (`M02`), Sinan Kabak (`M03–M04`)  
**Teslimat Kapsamı:** Rapor Bölüm 2.2 Adım 4 (Çapraz Veri Seti Genelleme), Bölüm 3.1 (`F05`, `Q01`, `Q02`), Bölüm 4.1 (`M04` Fail-Safe), Bölüm 6.2 (Tablo 6.2 Ablation Study), Bölüm 6.3 (`Tip-1..4` Yapılandırılmış Hata Analizi) ve Bölüm 8.2–8.3 (**8–9. Hafta Kilometre Taşı — 8. Hafta İterasyonu**)

---

## 1. Hafta 8 Deney ve Masaüstü Arayüz Mimarisi (`CLI <-> PC GUI` Ortak Veri Yolu)

8. haftada hem deneysel kanıt paketi (`EXP-0 / ABL-1..4`, 4 veri grubunda sıfır-ayar genelleme, `Tip-1..4` kök neden görselleri) hem de son kullanıcıların harici bir GUI çerçevesi kurmadan doğrudan Windows masaüstünde çalıştırabileceği yerleşik `Tkinter` + `Pillow` etkileşimli analiz uygulaması (`scripts/launch_week8_pc_gui.py`) tek bir deterministik oturum denetleyicisi (`DesktopAnalysisSession`, `src/m04/base.py -> ExperimentReporterBase` somut uygulaması) üzerinden birleştirilmiştir:

```mermaid
flowchart LR
    DATA["4 Uluslararası Veri Grubu<br/>(Aberystwyth | KOMATSUNA 4B | OPPD+Mısır | ChronoRoot NIR)"] --> M01["M01 Ön-İşleme<br/>(RGB ExG / NGB / Arkadan Aydınlatmalı NIR Agar)"]
    M01 --> M02["M02 Elastik Akış & 4B Köprü<br/>(Farnebäck | TV-L1 | R03 DIS + B3 Soft Güven)"]
    M02 --> M03["M03 Kinematik & Stres<br/>(4B Diverjans, B-Spline Green, Φ_stres)"]
    M03 --> SESS["DesktopAnalysisSession (ExperimentReporterBase)<br/>Önbellekli <=200ms 4-Panel & NaN/Inf Güvenlik Duvarı"]
    SESS -->|"Bit-Bit Aynı SHA-256 (seed=42)"| CLI["CLI Toplu Deney & Ablasyon<br/>(JSON / CSV / PNG)"]
    SESS -->|"Bit-Bit Aynı SHA-256 (seed=42)"| GUI["Etkileşimli Tkinter PC GUI<br/>(Kare Kaydırıcı + Canlı ms Rozeti + Uyarı Diyaloğu)"]
```

---

## 2. Kontrollü Deney ve Ablation Study (`EXP-0` ve `ABL-1..4` — Rapor Tablo 6.2)

Tüm ablasyon satırları **yalnızca ayrılmış `test` bölmeleri** (`Aberystwyth test`, `KOMATSUNA test: komatsuna_p01` ve kontrollü 4B kuraklık `test` çifti), aynı donanım ve sabit `seed = 42` (`1000` yeniden örneklemeli `%95` Bootstrap Güven Aralığı) üzerinde koşturulmuştur (`outputs/week8_ablation_gui/week8_ablation_and_cross_dataset_report.json` & `week8_ablation_table_metrics.csv`):

| Deney Kodu | Akış Motoru | `B1` ROI | `B2` Retinex | `B3` İleri-Geri | `B4` 4B Derinlik | Gama+Eğilme `EPE [px]` (`%95 GA`) | Diverjans `MAE [%]` (`%95 GA`) | Toprak Sahte Div. Düşüşü | `Tip-1` Örtüşme `MAE [%]` | 3B Sarkma+12° Eğilme `MAE [%]` | Kuraklık Kazanç (`ΔSaat`) / `F1` | `1024px` `p95 [sn]` |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **`EXP-0 (Base)`** | `Farnebäck` | Kapalı | Kapalı | Kapalı | 2B | `5.947` `[5.53, 6.34]` | `%57.76` `[46.07, 66.71]` | `%0.0` (`0.1873`) | `%49.77` | `%121.58` | `+56 sa` / `0.915` | `0.167` |
| **`ABL-1`** | `TV-L1` | **Açık** | Kapalı | Kapalı | 2B | `10.198` `[9.91, 10.48]` | `%67.60` `[43.41, 96.44]` | **`%100.0`** (`0.0000`) | `%3.07` (`-%93.8`) | `%121.58` | `+28 sa` / `0.591` | `0.323` |
| **`ABL-2`** | `TV-L1` | **Açık** | **Açık** | Kapalı | 2B | **`0.530`** `[0.48, 0.58]` | **`%4.86`** `[2.90, 7.18]` | **`%100.0`** | **`%1.61`** (`-%96.8`) | `%121.58` | `+28 sa` / `0.591` | `0.402` |
| **`ABL-3`** | `TV-L1` | **Açık** | **Açık** | **Açık** | 2B | **`0.530`** `[0.48, 0.58]` | **`%4.39`** `[2.35, 6.71]` | **`%100.0`** | **`%1.85`** (`-%96.3`) | `%121.58` | `+28 sa` / `0.591` | `0.783` |
| **`ABL-4 (Tam 4B)`** | **`TV-L1 + 4B`** | **Açık** | **Açık** | **Açık** | **4B** | **`0.530`** `[0.48, 0.58]` | **`%4.39`** `[2.35, 6.71]` | **`%100.0`** | **`%1.85`** (`-%96.3`) | **`%1.08`** (`<= %5`) | **`+56 sa` / `0.951`** | **`0.771`** |
| **`ABL-4-DIS`** *(R03 B-Planı)* | **`R03 DIS + 4B`** | **Açık** | **Açık** | **Açık** | **4B** | **`0.223`** `[0.20, 0.26]` | **`%3.57`** `[2.49, 4.93]` | **`%100.0`** | `%25.48` (`-%48.8`) | **`%1.08`** (`<= %5`) | **`+56 sa` / `0.951`** | **`0.316`** |

### Bileşen Katkılarının Mühendislik Yorumu
1. **`B1` (Toprak ROI Maskesi — `EXP-0 -> ABL-1`):** Arka plan toprak piksellerindeki sahte diverjansı (`0.1873 sa^-1`) **`%100.0`** oranında (`0.0000`) sıfırlamıştır. Ancak `B2` kapalıyken `TV-L1` parlaklık sabitliği ihlaline (`γ = 0.78 / 1.32`) karşı ham `Farnebäck`'ten daha hassas kalarak `EPE = 10.198 px` üretmiştir.
2. **`B2` (Retinex/CLAHE Işık Normalizasyonu — `ABL-1 -> ABL-2`):** `EPE` hatasını `10.198 px`'ten **`0.530 px`**'e (**`-%94.8`**) ve diverjans `MAE` hatasını `%67.60`'tan **`%4.86`**'ya indirerek `F02 <= 1.25 px` ve `F03 <= %5.0` eşiklerini eşzamanlı geçirmiştir.
3. **`B3` (İleri-Geri Örtüşme Maskesi — `ABL-2 -> ABL-3`):** Genel diverjans `MAE` değerini `%4.86 -> %4.39` düzeyine iyileştirmiş; iki yönlü akış nedeniyle `1024px` `p95` gecikmesi `0.402 -> 0.783 sn` (`+%94.8`, Rapor Bölüm 6.3'teki `+%80` maliyet öngörüsüyle tutarlı) olmuş, ancak **`<= 1.80 sn` (`Q01`)** bütçesinin rahatça içinde kalmıştır.
4. **`B4` (4B RGB-D Derinlik & Eğim Telafisi — `ABL-3 -> ABL-4`):** 3B yaprak sarkması (`10 mm`) + `12°` eğilme senaryosunda 2B hatasını **`%121.58 -> %1.08`** düzeyine çekerken, kuraklık serisinde erken tespit kazancını `+28.0 sa (F1 = 0.591)`'den **`+56.0 sa (F1 = 0.951)`**'e çıkarmıştır (`+28 saat` ek 4B erken tespit kazancı).

---

## 3. Dört Uluslararası Benchmark Veri Grubunda Sıfır-Ayar Çapraz Genelleme (Bölüm 2.2 Adım 4)

Tüm `M01/M02/M03` parametreleri yalnızca geliştirme (`dev`) kümesinde sabitlenmiş; **hiçbir eşik veya ağırlık değiştirilmeden** 4 farklı kamera, modalite ve bitki türünün ayrılmış `test` bölmelerinde çalıştırılmıştır:

| Benchmark Grubu | Modalite & Örnekleme | Ayrılmış `TEST` Kapsamı | Kinematik Büyüme / Erken Tespit Çıktısı | Poligonal Green Uyumu (`>= %95`) | Çökme (`Q02`) |
|---|---|---|---|---|---|
| **1. Aberystwyth Leaf** | `RGB` (`Δt = 0.25 sa` + gece boşluklu `24 sa` eş-faz) | `3` aktif `test` saksısı (`pot_09, 11, 12`; `pot_02` boş) | `24 sa` eş-faz büyümesi: `+0.0033 .. +0.0058 sa^-1` | **`%97.94`** (`0.9647 – 0.9892`) | **`0`** |
| **2. KOMATSUNA RGB-D** | `4B RGB-D` (`Δt = 4.0 sa`, Kinect v2) | `komatsuna_p01` (`51` geçerli 4B adım, `8` bebek fide atlandı) | 4B net büyüme: `+0.0143 sa^-1` (`24 sa` eş-faz: `+0.0109 sa^-1`); `F04 = +56 sa (F1 = 0.951)` | **`%99.35`** | **`0`** |
| **3. OPPD & Zenodo `10991581` Mısır** | `RGB` & `NGB` Yan-Görünüm (`Δt = 24.0 sa`, Nyquist $\gamma = 0$) | `2` `OPPD test` + `maize_t01_p02_drought` vs `p03_control` | `OPPD` makro büyüme; gerçek mısırda renk alarmından **`+6 gün (+144.0 sa)`** erken kuraklık alarmı | **`%98.62`** *(OPPD)* | **`0`** |
| **4. ChronoRoot 2.0** | Tek-kanallı `NIR` (`ExG` bypass, `2464x3280` arkadan aydınlatmalı agar plakası) | `3` `test` plakası (`rpi15_cam2`, `rpi7_cam1`, `rpi7_cam3`) | `2` aktif fide plakası (`%0.19–%0.20` fide alanı) başarıyla işlendi; `rpi7_cam3` düşük alanlı `2` adım `M01` fail-safe ile şeffaf atlandı | **`%99.10`** *(Aktif 2 plaka: `%99.31` ve `%98.90`)* | **`0`** |

---

## 4. Yapılandırılmış 4 Sınıflı Kök Neden Hata Analizi (Bölüm 6.3 `Tip-1 .. Tip-4`)

`outputs/week8_ablation_gui/week8_error_taxonomy_root_causes.png` görsel tanı panelinde 4 hata sınıfının ham girdi, önlemsiz hata haritası ve çözüm sonrası ara katman görselleri yan yana üretilmiştir:

| Hata Sınıfı | Kök Neden | Önlemsiz Hata | Çözüm & Sonrası Hata | Maliyet / Not |
|---|---|---|---|---|
| **Tip-1: Yaprak Örtüşmesi (*Self-Occlusion*)** | Üst yaprağın alt yaprak üzerine kaymasıyla doku kaybolur, sınırda sahte negatif diverjans oluşur. | Ham Diverjans `MAE = %24.77` | `B3` ileri-geri tutarlılık maskesi -> **`MAE = %4.75`** (**`-%80.8`**) | `+%104.5` ek çift-yönlü akış süresi (`p95 = 0.78 sn <= 1.80 sn`). |
| **Tip-2: Toprakta Yosun / Yeşil Arka Plan** | Nemli topraktaki yeşil alg/yosun (veya `KOMATSUNA p01` sol kenarındaki yeşil su borusu) `ExG`'ye sızar. | Ham `ExG` `mIoU = 0.8031` | `M01` bağlı bileşen + merkez Öklid kısıtı -> **`mIoU = 0.9606`** (`%100` yosun reddi) | `komatsuna_p01` test borusu (`mIoU = 0.9122`) test sızıntısı yapmamak için şeffaf raporlandı. |
| **Tip-3: Hızlı Sirkadiyen Sıçrama (`> 15 px`)** | `Δt >= 4 sa` aralıkta `33.7 px` büyük yer değiştirme doğrusal optik akış varsayımını bozar. | Ön-hizalamasız `EPE = 7.1155 px` | Kaba-ince piramit + maske afin ön-hizalama -> **`EPE = 0.8263 px`** (**`-%88.4`**) | `F02 <= 1.25 px` eşiğinin altında. |
| **Tip-4: Speküler Yaprak Parlaması (`>= 250`)** | Islak yapraktaki 255 doygunluktaki LED yansımaları uzamsal gradyanı sıfırlar. | Önlemsiz parlama bölgesi `EPE = 0.9660 px` | `M01` Telea inpainting + `M02` `deglare` -> **`EPE = 0.6104 px`** (**`-%36.8`**) | Parlama çapı çok büyüdüğünde (`> 20 px`) doku detayı kısmen yumuşayabilir. |

### Şeffaf Sınır Durumları ve Başarısız Örnekler Özeti
Proje boyunca hiçbir başarısız veya düşük güvenli örnek gizlenmemiştir: (1) `komatsuna_p01` test sol kenarındaki yeşil hidroponik boru (`mIoU = 0.9122`), (2) `komatsuna_p03` geç evre saksı doygunluğu (`W6 F1 = 0.0625 -> W7 R06 F1 = 0.8158`, doygun kontrolde `5` yanlış alarm), (3) `maize_t01_p04` sağ kadraj kenarından taşan mısır yaprakları, (4) `OPPD G1/G2` mevsimsel sera farkı, (5) `ChronoRoot rpi7_cam3` `< %0.1` fide alanlı karelerinin `M01` fail-safe ile şeffaf atlanması.

---

## 5. `F05` Etkileşimli Masaüstü Analiz Uygulaması (`Tkinter PC GUI`) ve `M04` Güvenlik Duvarı

`scripts/launch_week8_pc_gui.py` (`--headless-smoke` ve canlı pencere modu) ile danışman kontrol sorusu (*"Sonuçlar PC arayüzünden ve CLI üzerinden tekrarlanabilir mi?"*) nicel olarak kanıtlanmıştır (`outputs/week8_ablation_gui/week8_pc_gui_dashboard_preview.png`):
- **CLI vs PC GUI `%100` Tekrarlanabilirlik (`F05`, `seed = 42`, `komatsuna_p01`):**
  - `CLI JSON SHA-256`: `ba326441f50f18f3bd85066d0928faae331458f7aca6b0ae734988e4d04a8d2b`
  - `GUI JSON SHA-256`: `ba326441f50f18f3bd85066d0928faae331458f7aca6b0ae734988e4d04a8d2b` (**`%100` Özdeş**)
  - `CLI CSV SHA-256`: `2ac344b5b1f9b7f28ea3866de56c2708d25cd038ab202e63cc18054988a5e773`
  - `GUI CSV SHA-256`: `2ac344b5b1f9b7f28ea3866de56c2708d25cd038ab202e63cc18054988a5e773` (**`%100` Özdeş**)
- **Kare Geçiş Tepki Süresi (`F05 <= 200 ms`, `24` önbellekli 4-panel kare):** Ortalama **`0.0175 ms`**, **`p95 = 0.0320 ms`**, maksimum **`0.0801 ms`** (`<= 200 ms` sınırının `6000x` altında).
- **`M04` Fail-Safe (`Q02`, Bölüm 4.1):** Geçersiz klasör (`timestamps.csv` eksik) veya `NaN/Inf` metrik durumunda uygulama çökmeden (`0` unhandled exception) `error_dump.json` kaydı yazar ve masaüstünde `messagebox.showwarning` diyaloğu gösterir (`test_f05_pc_gui_session_sub200ms_frame_switch_sha256_parity_and_nan_failsafe` ile doğrulandı).

---

## 6. Haftalık Mühendislik Savunması: 4 Temel Soru (Bölüm 8.3 — 8. Hafta)

1. **Çözülen Teknik Problem:** (a) Boru hattındaki her bir bileşenin (`B1` ROI, `B2` Retinex, `B3` İleri-Geri Örtüşme, `B4` 4B Derinlik) nihai başarıya katkısının Rapor Tablo 6.2 düzeninde ayrı ayrı kanıtlanması; (b) `ChronoRoot 2.0` arkadan aydınlatmalı agar plakalarında Otsu polarite terslenmesinin çözülerek 4 uluslararası veri grubunun tamamında sıfır-ayar çapraz genellemenin doğrulanması; (c) CLI ile `%100` `SHA-256` eşliğine sahip, `<= 200 ms` tepkili masaüstü PC GUI'nin kurulması.
2. **Tasarım Kararı ve Gerekçesi:** (a) `ChronoRoot` NIR plakalarında koyu fide deliklerini doldurup (`RETR_EXTERNAL` dolgu + iç erozyon) yerel arka plan zarfı çıkarması (`local_bg - blur`) kullanıldı; (b) `M04` PC GUI için ek bağımlılık gerektirmeyen Python yerleşik `tkinter` + `Pillow` seçilip `ExperimentReporterBase` üzerinden `DeterministicMVPReporter` ile aynı serileştirme paylaşılarak CLI-GUI `SHA-256` sapması mimari olarak imkânsız hale getirildi ve 4 panelli kareler önbelleklenerek `p95 = 0.032 ms` gezinme sağlandı.
3. **Doğrulama Kanıtı:** `ABL-4 (Tam 4B)` ayrılmış test kümesinde tüm eşikleri eşzamanlı geçti (`EPE = 0.530 px`, `MAE = %4.39`, `SoilDrop = %100`, `4D-MAE = %1.08`, `Kuraklık = +56 sa / F1 = 0.951`, `p95 = 0.771 sn`); 4 veri grubunda `0` çökme ile `%97.94 – %99.35` Green uyumu elde edildi; `F05` CLI-GUI `SHA-256` `%100` eşleşti; tüm depoda otomatik `pytest` paketi eksiksiz geçti.
4. **Gelecek Haftanın (9–10. Hafta Final) Teknik Riski ve Hazır B-Planı:** 9. haftada Sinan Kabak'ın `src/m04/` GUI geliştirmeleri ile Ahmet Eren Aktaş'ın son `src/m02/` güncellemelerinin final deposunda birleştirilmesi ve 10. hafta canlı savunmada beklenmedik bozuk/farklı çözünürlüklü bir girdi klasörü verildiğinde canlı kod değişikliği yapılması en kritik risktir. **Hazır B-Planı:** Tüm yeni modüller `src/m02/`, `src/m03/` ve `src/m04/base.py` dosyalarına dokunmadan sözleşme tabanlı geliştirildiğinden birleştirme çakışması sıfıra indirilmiştir; canlı savunma öncesi 9. haftada tam entegrasyon duman testi, beklenmedik girdi stres testi ve 12–18 sayfalık Birleştirilmiş Final Teknik Raporu hazırlanacaktır.
