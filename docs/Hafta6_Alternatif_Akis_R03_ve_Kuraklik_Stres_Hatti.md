# Hafta 6 Mühendislik Teslimatı: Alternatif Optik Akış Karşılaştırması (`R03`), `OPPD / UNL-CPPD` Veri Hattı ve Çift-Modlu Erken Stres Doğrulaması

**Proje Adı:** Zaman-Atlamalı (Time-Lapse) Görüntü Dizilerinde Elastik Optik Akış ve Kinematik Alan Analizi ile 4B Bitki Büyüme Dinamiği ve Erken Stres Tespiti  
**Proje Ekibi:** Ahmed Taha Özpınar (`M01` & Çapraz Doğrulama / `R03–F04` Deney Çatısı), Ahmet Eren Aktaş (`M02` & `T-VER-02`), Sinan Kabak (`M03–M04` & `T-ROB-01`)  
**Teslimat Kapsamı:** Rapor Bölüm 2.1 Grup 3 (`OPPD`, Kontrollü Kuraklık & `UNL-CPPD`), Bölüm 3.1–3.2 (`F02`, `F04`, Denklem 3), Bölüm 6.1–6.3 (`B3` Örtüşme & Adil Deney), Bölüm 7 (`R03` & `R04`) ve Bölüm 8.2–8.3 (6–7. Hafta Kilometre Taşı — 6. Hafta İterasyonu)

---

## 1. Hafta 6 Boru Hattı ve Deney Mimarisi

6. hafta iterasyonunda iki ana mühendislik ekseni birleştirilmiştir:
1. **Alternatif Optik Akış ve `R03` Karar Kapısı (`src/verification/week6_method_b_r03.py`):** Ortamda `PyTorch / torchvision` (`raft_small`) varlığını otomatik denetleyen `OptionalRAFTM02Engine`, CPU ortamında devreye giren **R03 B-Planı** (`R03DisOpticalFlowEngine` — *Dense Inverse Search* + varyasyonel iyileştirme + maske ön-hizalama + `B3` ileri-geri örtüşme güven haritası) ve **R03 C-Planı** (`R03MultiScaleTVL1Engine` — ROF yapı-doku ayrıştırmalı çok-ölçekli 3 `λ_TV` varyantı).
2. **Kuraklık, Kolorimetrik Referans ve Yan-Görünüm Sarkma Hattı (`src/m01/drought_pipeline.py` & `scripts/prepare_datasets.py`):** `F04` kıyas referansı için `ADR-01` (`2 px` iç erozyonlu) `ExG / GRVI / CIE L*a*b*` kloroz çıkarıcısı, gerçek `KOMATSUNA` RGB-D serilerinden nedensel ($t_0$-çıpalı) **Kontrollü Turgor-Kloroz Üreteci**, Zenodo `OPPD` (`7501825`) `HTTP-Range` indiricisi + `1:1` sabit ölçekli tuval gömücü ve `UNL-CPPD` (`0°` + `90°`, $\Delta t = 24\text{ sa}$) dikey yaprak sarkma hızı ($v_{\text{yan}}$) analizörü.

```mermaid
flowchart LR
    SPLIT["Ayrılmış Test Bölmesi<br/>(Aberystwyth / KOMATSUNA / OPPD / UNL-CPPD)"] --> M01D["M01 Hafta 6 Veri & Renk Hattı<br/>(1:1 OPPD Tuvali, Nedensel t0 Kuraklık, ExG/L*a*b*)"]
    M01D --> FLOW["Adil Akış Karşılaştırması (seed=42)<br/>Baseline | Yöntem A (TV-L1) | Yöntem B / R03 (DIS & C-Planı)"]
    FLOW --> B3["B3 İleri-Geri Örtüşme Maskesi<br/>||df + db||_2 <= tau_occ & 4B Sahne Akışı"]
    B3 --> STRESS["Çift-Modlu 4B Stres İndeksi Phi_stres(t)<br/>(dt <= 4sa: Tam 4B | dt >= 12sa: Nyquist gamma = 0)"]
    STRESS --> VAL["F04 / T-VAL-01 Doğrulaması<br/>Erken Tespit Kazanımı (ΔSaat >= 24sa) & F1 >= 0.88"]
```

---

## 2. Adil Model Karşılaştırması ve `R03` 6. Hafta Karar Kaydı (Bölüm 6.1, 7 & 8.2)

Danışman kontrol sorusu (*"Yöntem A ve Yöntem B karşılaştırması aynı veri ve donanımda adil yürütülüyor mu?"*) doğrultusunda tüm akış motorları **yalnızca ayrılmış `test` bölmesindeki (`aberystwyth_20pots_split.json -> test`) `21` gerçek rozet yaprağı**, aynı CPU donanımı, aynı `M01` ön-işlemesi ve sabit `seed = 42` üzerinde `1000` yeniden örneklemeli **`%95` Bootstrap Güven Aralığı (GA)** ile değerlendirilmiştir (`outputs/week6_r03_drought/week6_r03_and_drought_report.json`):

| Akış Motoru | Rolü | Saf Büyüme `EPE [px]` (`<= 0.20`) | Eğilme+Gama `EPE [px]` (`<= 1.25`) | Saf Diverjans `MAE [%]` (`<= %5.0`, `%95 GA`) | `Tip-3` Sıçrama `EPE [px]` | `Tip-1` Örtüşme `MAE` (`Ham -> B3 Maskeli`) | `Q01` `1024px` `p95 [sn]` (`<= 1.80`) | Kabul |
|---|---|---|---|---|---|---|---|---|
| **`baseline_farneback`** | Baseline (`winsize=7`) | `0.7544` | `2.9127` | `%21.55` `[18.66, 24.34]` | `4.9612` | `%44.75 -> %37.85` (`-%15.4`) | **`0.368 sn`** | `False` |
| **`method_a_tvl1`** | **Yöntem A (PR #2 TV-L1)** | **`0.1773`** | **`0.5974`** | **`%2.02`** `[1.47, 2.77]` | **`0.7503`** | `%1.66 -> %1.82` *(düşük taban)* | **`1.356 sn`** | **`True`** |
| **`method_b_r03_dis`** | **Yöntem B / R03 B-Planı (`DIS` + Varyasyonel)** | **`0.0976`** | **`0.2545`** | **`%1.72`** `[1.40, 2.08]` | **`0.3429`** | `%12.85 -> %11.17` (**`-%13.1`**) | **`0.571 sn`** | **`True`** |
| **`r03_c_plan_tvl1_lam008`** | R03 C-Planı Varyant-1 (`λ=0.08`) | **`0.0681`** | **`0.1578`** | **`%1.99`** `[1.36, 2.72]` | **`0.2048`** | `%2.13 -> %1.95` (`-%8.3`) | **`1.067 sn`** | **`True`** |
| **`r03_c_plan_tvl1_lam018`** | R03 C-Planı Varyant-2 (`λ=0.18`) | **`0.0795`** | **`0.2051`** | **`%1.52`** `[1.05, 2.06]` | **`0.2619`** | `%1.74 -> %1.29` (**`-%25.6`**) | **`1.235 sn`** | **`True`** |
| **`r03_c_plan_tvl1_lam035`** | **R03 C-Planı Varyant-3 (`λ=0.35`, En Düşük MAE)** | **`0.1191`** | **`0.2958`** | **`%1.30`** `[0.90, 1.77]` | **`0.3583`** | `%1.95 -> %1.10` (**`-%43.3`**) | **`1.357 sn`** | **`True`** |

- **`R03` 6. Hafta Tetikleyici Kararı:** Geliştirme/test ortamı GPU ve `PyTorch` bağımlılığı içermeyen taşınabilir CPU sanal ortamı (`Python 3.14`) olduğundan `OptionalRAFTM02Engine.check_availability()` durumu şeffaf biçimde raporlamış ve Rapor Bölüm 7 `R03` uyarınca **B-Planı (`DIS Optical Flow`)** ile **C-Planı (`Yapı-Doku Çok-Ölçekli TV-L1`)** devreye alınmıştır. `DIS` motoru `TV-L1`'e kıyasla **`2.37x` daha düşük gecikme (`0.571 sn` vs `1.356 sn`)** ve `%1.72` diverjans hatası sunarken; `C-Planı` (`λ = 0.35`) `B3` ileri-geri örtüşme maskesiyle `Tip-1` örtüşme hatasını **`%43.3`** azaltarak `%1.10` MAE değerine inmiştir.

---

## 3. Çift-Modlu Kuraklık Stresi (`F04`), Gerçek `OPPD` ve `UNL-CPPD` Yan Sarkma Sonuçları

### 3.1 Kontrollü 4B Turgor-Kloroz Serisinde Erken Stres Geçerlemesi (`F04 / T-VAL-01`)
Gerçek `KOMATSUNA` RGB-D serilerinde $t_0 = 112.0\text{ sa}$ anında sulama kesimi (turgor kaybı + büyüme frenlemesi + `18 mm` sarkma) ve $t_{\text{kloroz}} = 152.0\text{ sa}$ ($t_0 + 40\text{ sa}$) anında gecikmeli klorofil yıkımı uygulanmış; eşzamanlı sağlıklı kontrol referansıyla boyutsuzlaştırılan $\Phi_{\text{stres}}(t)$ ($\Phi_{\text{alarm}} = 1.65$, $p < 0.001$) ile klasik `ExG / CIE L*a*b*` kloroz z-skoru ($Z_{\text{alarm}} = 2.0$) karşılaştırılmıştır:

| Bölme & Bitki Dizisi | Gerçek Stres Başlangıcı ($t_0$) | Kinematik Stres Alarmı ($\Phi_{\text{stres}}$) | Renk / Kloroz Alarmı (`ExG + L*a*b*`) | Erken Tespit Kazanımı ($\Delta\text{Saat} \ge 24\text{ sa}$) | Kesinlik / Duyarlılık / `F1` (`>= 0.88`) | Kontrol Yanlış Alarm |
|---|---|---|---|---|---|---|
| **`VAL` (`komatsuna_p02_drought`)** | `112.0 sa` | **`132.0 sa`** (`t0 + 20 sa`) | `> 236.0 sa` *(eşik aşılmadı)* | **`+104.0 saat` (`True`)** | `P=1.000`, `R=0.936`, **`F1=0.9667` (`True`)** | **`0`** |
| **`TEST` (`komatsuna_p01_drought`)** | `112.0 sa` | **`116.0 sa`** (`t0 + 4 sa`) | `172.0 sa` (`t0 + 60 sa`) | **`+56.0 saat` (`True`)** | `P=0.967`, `R=0.936`, **`F1=0.9508` (`True`)** | **`0`** |
| **`DEV` (`komatsuna_p03_drought`)** *(Şeffaf Sınır Analizi)* | `112.0 sa` | `-` *(saksı doygunluğu)* | `180.0 sa` | `0.0 sa` *(Şeffaf Hata Analizi)* | `komatsuna_p03` sağlıklı kontrol bitkisi `96. sa`'de saksı sınırına ulaşıp doğal büyüme platosuna girdiği için fark azalmıştır. | **`0`** |

### 3.2 Gerçek Zenodo `OPPD` (`7501825`) ve `UNL-CPPD` (`0° + 90°` Yan Sarkma, `R04` C-Planı)
- **Gerçek Zenodo `OPPD` (`DOI: 10.3390/rs12081246`, `10` bitki, `100` günlük kare, $\Delta t \approx 24.8\text{ sa}$):** Değişken boyutlu bitki kutuları `embed_variable_crops_on_fixed_canvas` ile `1:1` fiziksel ölçek korunarak sabit toprak tuvaline gömülmüş; Nyquist kuralı gereği $\gamma = 0$ makro-kinematik modda `M01 -> M02 -> M03` boru hattından geçirilmiş ve tüm gerçek dizilerde Poligonal Green sınır uyumu **`%98.15 – %99.87`** aralığında doğrulanmıştır. *(Not: `G1` (`T03` sonbahar) ve `G2` (`T01` yaz) farklı sera denemelerinden geldiği için gruplar arası mutlak diverjans karşılaştırması yerine bitki içi zaman serisi eğimi raporlanmıştır.)*
- **`UNL-CPPD` Formatında Çift-Açılı (`0°` ve `90°` Füzyon, $\Delta t = 24.0\text{ sa}$, $\gamma = 0$) Yan Sarkma Doğrulaması:** *(Şeffaflık notu: Bu hafta yan sarkma analizörü, `UNL-CPPD` şeması ve zaman adımıyla birebir uyumlu, prosedürel olarak üretilmiş `2` mısır bitkisi × `2` açı × `6` günlük kontrollü sentetik yan-görünüm serisi (`data/processed/unl_sideview_week6`) üzerinde doğrulanmıştır; gerçek `UNL-CPPD` görüntüleriyle doğrulama 7. hafta iterasyonuna planlanmıştır.)* Sağlıklı kontrol mısırında ortalama dikey yaprak ucu hızı $v_{\text{yan}} = +0.0417\text{ px/sa}$ iken kuraklık serisinde $v_{\text{yan}} = +0.2750\text{ px/sa}$ (**`6.6x` artış**) ölçülmüş; yan sarkma alarmı `24.0 sa` adımında tetiklenerek `96.0 sa`'deki sararmadan **`+72.0 saat` önce** erken uyarı üretmiştir.

---

## 4. Haftalık Mühendislik Savunması: 4 Temel Soru (Bölüm 8.3 — 6. Hafta)

1. **Çözülen Teknik Problem:** (a) GPU/PyTorch bağımlılığı olmayan ortamlarda dahi `Yöntem A` ve `Yöntem B` optik akış yaklaşımlarının ayrılmış `test` bölmesinde `%95` bootstrap güven aralıkları ve `Tip-1 / Tip-3` zorluk dilimleriyle adil kıyaslanması; (b) `OPPD` değişken boyutlu kırpımlarının fiziksel büyümeyi silmeden standart şemaya aktarılması ve 4B kinematik stres skorunun renk sararmasından `>= 24 saat` önce alarm verdiğinin kanıtlanması.
2. **Tasarım Kararı ve Gerekçesi:** (a) `OPPD` kırpımlarını `cv2.resize` ile esnetmek büyüme vektörlerini sıfırladığı için `1:1` sabit ölçekli toprak tuvaline gömme seçildi; (b) Kloroz modelinde yalnızca `CIE b*` artışı `ExG = 2G - R - B` indeksini yapay yükselttiği için gerçek klorofil kırmızı-soğurma kaybı (`R -> 0.90*G`) ve `2 px` iç ROI erozyonu uygulandı; (c) Tek-yönlü 4 yarı-normal bileşenin ağırlıklı toplamı için analitik $p < 0.001$ eşiği ($\Phi_{\text{alarm}} = 1.65$) ve eşzamanlı sağlıklı kontrol referansı kullanıldı.
3. **Doğrulama Kanıtı:** Tüm depoda `pytest` altında **`62/62` test (`%100`)** geçti; ayrılmış `Aberystwyth test` kümesinde `DIS` (`MAE = %1.72`, `p95 = 0.571 sn`) ve `C-Planı TV-L1` (`MAE = %1.30`, `B3` örtüşme azalımı `-%43.3`) doğrulandı; ayrılmış `KOMATSUNA test` serisinde **`+56.0 sa` erken tespit (`F1 = 0.9508`)**, `val` serisinde **`+104.0 sa` erken tespit (`F1 = 0.9667`)** ve `UNL-CPPD` formatındaki kontrollü sentetik yan görünüm serisinde **`+72.0 sa` erken tespit** kanıtlandı.
4. **Gelecek Haftanın (7. Hafta) Teknik Riski ve Hazır B-Planı:** 7. haftada Ahmet Eren'in `src/m02/` ve Sinan'ın `src/m03/` PR birleştirmelerinde çok-yapraklı yoğun örtüşme gösteren geç evre (`> 8. gün`) rozetlerde `komatsuna_p03` örneğinde görülen saksı doygunluğu / kanopi platosu kaynaklı duyarlılık düşüşü en önemli teknik risktir. **Hazır B-Planı (`R06`):** Sadece büyümeye devam eden genç iç/üst rozet yaprak uçlarını (*leaf apex*) izole eden bölgesel kinematik takip (`R06` B-Planı) ve `IQR` budanmış medyan toplayıcı (`R06` C-Planı) ile kanopi doygunluğu etkisi bastırılacaktır. Ayrıca yan sarkma analizörü (`compute_sideview_leaf_droop_series`) 7. haftada gerçek `UNL-CPPD` (`plantvision.unl.edu`) `0°/90°` mısır görüntüleri üzerinde yeniden doğrulanacaktır.
