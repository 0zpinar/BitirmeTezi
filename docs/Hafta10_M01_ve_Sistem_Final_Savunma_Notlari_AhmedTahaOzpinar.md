# Hafta 10 – M01, Doğrulama ve PC GUI v2 Final Savunma Notları (Ahmed Taha Özpınar)

Proje Raporu Bölüm 8.2 (10. Hafta): *"Birleştirilmiş Final Teknik Raporu (12–18 sf) ve Canlı PC Uygulaması Savunması. Danışman Kontrolü: Beklenmedik girdide sistem davranışını yorumlama ve canlı kod değişikliği yetkinliği."* Bu not `M01`, `T-VER-01`, sistem entegrasyonu, `PC GUI v2` ve harici doğrulama bölümlerim içindir.

---

## 1. Canlı Gösterim Sırası (≈ 6–8 Dakika)

1. **`M01` Sözleşmesi ve Fail-Safe Akışı (`src/m01/preprocessing.py`, satır `485–630`):**
   - `M01Preprocessor.process(pair: RawFramePair) -> M01Output` sırası:
     1. Şekil/`NaN` kontrolü (`pair.validate_shapes()`),
     2. Zaman aralığı (`dt ≤ 0` veya `dt > 2× periyot` → `ERR_INVALID_FRAME`),
     3. Karanlık gece (`μ < 15.0`) ve LED aşırı pozlama (`μ ≥ 248.0` veya `%85` doygunluk → `ERR_INVALID_FRAME`),
     4. Speküler parlama yamama (`_inpaint_specular_highlights`, `≥ 250`),
     5. Modaliteye göre ROI (`RGB ExG+LAB`, `NGB NDVI_NGB`, `ChronoRoot NIR` agar polarite çözümü) + `R05` `ECC/ORB` kamera hizalama + Laplacian bulanıklık tanısı,
     6. Bebek fide/boş saksı kontrolü (`alan < %1` → `ERR_INVALID_FRAME`),
     7. `ADR-01` `2 px` sınır erozyonu + arka plan çıpalı ışık eşitleme + yumuşak toprak nötrleme (`pre_flow_roi_isolation`) + `ADR-03` derinlik temizliği (`Z ≤ 0` ve `3 px` *flying pixel*).
2. **Çapraz Doğrulama (`T-VER-01`):** `src/verification/synthetic_simulator.py` içinde kütle merkezi `x_c` etrafında `∇ · V = 2α` simülatörü ve `scene_flow_4d.py` 4B düzeltmesi (`%121.7 → %1.08–%1.89`).
3. **Canlı Masaüstü Uygulaması (`PC GUI v2`):**
   ```powershell
   .\.venv\Scripts\python.exe scripts/launch_week9_pc_gui.py
   ```
   - **Sekme 1 (Görünüm — Minimalist 4-Panel):** Hazır serilerden `Grup2_KOMATSUNA_4D_Drought` veya 2-fazlı harici `Harici · NPEC Kinoa 2-Fazlı (Pasto: Büyüme → Kuruma)` / `Harici · NPEC Kinoa Sağlıklı Kontrol (Hiç Kurumayan)` / `Harici · Fittonia Sulama Sonrası Canlanma (3.5 sa)` seçilip `Oynat` + `←/→` ile gerçek yaprak fotoğrafı, `Φ_stres(t) > 1.65` kırmızı alarm eşiği, B-spline Green konturu ve canlı çizim süresi gösterilir.
   - **Sekme 2 (3-Motor & Atlanan Kareler):** `Farnebäck`, `TV-L1` ve `R03 DIS` canlı karşılaştırma tablosu ile şeffaf `skipped_steps` hata kodları gösterilir.
4. **Otomatik Testler (Hızlı Komut):**
   ```powershell
   .\.venv\Scripts\pytest.exe tests/test_m01_pipeline.py tests/test_m01_capraz_sinan.py tests/test_t_ver_01_simulator.py tests/test_external_validation.py -q
   ```
   *(Tüm ekip test paketi: `.\.venv\Scripts\pytest.exe` → `188 passed, 1 xfailed`.)*

---

## 2. Jüriye Gösterilecek Ana Sayılar

| Ölçüt | Hedef | Ölçülen Doğrulanmış Sonuç | Kaynak |
|---|---|---|---|
| **`F01` ROI `mIoU` & Gama Sapması** | `mIoU ≥ 0.92`, sapma `≤ %5.0` | Birleşik `test mIoU = 0.9306` (`Aberystwyth test: 0.9364`, `KOMATSUNA: 0.9133`); sapma **`%0.178`** | Hafta 3, 9 |
| **`ADR-01` & `R05` & `R02` & `ADR-03`** | Sınır `≥ %40`, `SNR ≥ 2`, `RMSE` düşük | Sınır RMSE **`-%64.77`**; `R05` titreme **`-%93.41`** (`0.1285 px`); `R02` `SNR: 1.98x → 13.72x`; `ADR-03` `RMSE: 243.2 → 1.68 mm` | Hafta 3, 4 |
| **`F02` / `F03` (`T-VER-01` & Green)** | Saf `EPE ≤ 0.20`, `MAE ≤ %5.0`, Green `≥ %95` | `TV-L1`: `0.142 px`, `MAE %0.45`; `DIS`: `0.090 px`, `MAE %0.69`; 4-Grup Green: **`%97.94 – %99.35`** | Hafta 5–9 |
| **`F04` Erken Stres Geçerlemesi** | Renkten `≥ 24 sa` önce, `F1 ≥ 0.88` | `KOMATSUNA test`: **`+56.0 sa (F1 = 0.9508)`**; Gerçek Mısır `Trial001`: **`+144.0 sa (+6 gün)`** | Hafta 6, 7 |
| **Harici Dağılım-Dışı (2-Fazlı NPEC Kinoa + Fittonia)** | Sıfır ayar, Faz 1 & kontrolde `0` yanlış alarm | `Pasto` (`24` gün, `+%71.8 → -%16.5`): Faz 1 `0` alarm, Faz 2 `TV-L1` `288 sa` (`Φ=3.82`); `Bastille` (`+%40.0 → -%21.3`): `TV-L1` `528 sa` (`Φ=12.68`); Kontroller & *Fittonia* (`3.5 sa` canlanma) `TV-L1`: **`0`** kalıcı yanlış alarm | Hafta 10 |
| **`F05` `PC GUI v2` & Determinizm** | `SHA-256 = %100`, geçiş `p95 ≤ 200 ms` | 3-motor, 4-grup & Kinoa **`%100 SHA-256`**; Uçtan uca Tk çizim: **`PIL 20.20 ms`**, **`PPM P6 27.12 ms`** | Hafta 8, 9 |
| **`Q01` `1024×1024` HD Süre** | `p95 ≤ 1.80 sn/çift` | `TV-L1: 1.201 sn`, `Farnebäck: 1.224 sn`, `R03 DIS: 1.246 sn` (`i7-13700HX`, Win 11) | Hafta 9 |
| **`Q02` Hata Dayanıklılığı** | `0` çökme, kodlu hata | `S1–S8` stres **`8/8`**, Sinan `M01` çapraz testi **`12/12`**, toplam paket **`188 passed, 1 xfailed`** | Hafta 9, 10 |

---

## 3. Beklenmedik Girdide `M01` ve `PC GUI v2` Ne Yapar? (`S1–S8` + Sinan'ın 12 Çapraz Testi)

| Beklenmedik / Bozuk Girdi | Hata Kodu / Mekanizma | Sistemin Gerçek Davranışı (`0` Çökme) |
|---|---|---|
| `timestamps.csv` eksik veya geçersiz klasör (`S1`) | `ERR_INVALID_DIRECTORY` | `error_dump.json` yazar; GUI'de `messagebox.showwarning` diyaloğu gösterir |
| Dizi ortasında `0`-bayt veya yarım kalmış PNG/JPEG (`S2`) | `ERR_CORRUPT_INPUT` | `run_m01_timeseries(..., isolate_corrupt_frames=True)` yalnızca bozuk çifti yalıtır; sağlam adımlar kesintisiz işlenir |
| Karanlık gece karesi (`μ < 15`) veya LED aşırı pozlama (`μ ≥ 248` / `%85` doygun) (`S3`) | `ERR_INVALID_FRAME` | Çifti `skipped_steps` tablosuna şeffafça yazar; grafikte gece/veri boşluğu kesikli şerit olarak görünür |
| `dt ≤ 0`, negatif zaman veya `≥ 6 sa` veri kopması + karışık dosya sırası (`S4`) | `ERR_INVALID_FRAME` + kronolojik sıralama | Kareleri zamana göre sıralar, kopan aralığı atlar ve net büyümeyi `24 sa` eş-faz (`I_t → I_{t+24sa}`) çiftinden hesaplar |
| Dizi ortasında farklı çözünürlüklü kare (`320×240`) (`S5`) | `ERR_RESOLUTION_MISMATCH` | Uyumsuz çifti yalıtıp atlar; geri kalan karelerle seriyi sürdürür |
| Kare olmayan `RGB-D` + derinlik/RGB boyut farkı + `Z ≤ 0` delikleri (`S6`) | Otomatik `INTER_NEAREST` + `ADR-03` | Derinliği RGB boyutuna otomatik örnekler, `Z ≤ 0` ve `3 px` sınır uçuşan piksellerini temizler |
| Kamera odak kayması (bulanıklık) + saksı toprağında yosun (`S7`) | `Tip-2` CC filtresi + `blur_warning` | Yosunu `%100` reddeder; `Laplacian var < 12.0` ise `blur_warning = 1.0` tanı bayrağı üretir |
| `NaN / Inf` zehirli metrik veya tensör (`S8`) | `ERR_CORRUPT_INPUT` | `M01` girişte reddeder; `M04` `DesktopAnalysisSession` dışa aktarımda `error_dump.json` ile yakalar |
| `NGB` (`R=NIR`) mısır karesine yanlışlıkla `RGB ExG` verilmesi | `ERR_INVALID_FRAME` (`alan < %1`) | Sahte büyüme üretmez; otomatik profil `_resolve_sequence_profile` ile `camera_mode="NGB"` seçilir |
| Savunma bilgisayarında `Pillow` paketi eksikse | `stdlib_PPM_P6` geri dönüşü | `Tkinter` arayüzü saf Python standart kütüphanesi `PPM P6` aktarımıyla (`p95 = 27.12 ms`) çalışmayı sürdürür |

---

## 4. Canlı Kod Değişikliği İçin 6 Hazır Tek-Satırlık Örnek

Jüri *"Kodda bir parametreyi değiştirip sonucunu canlı göster"* derse en hızlı ve risksiz 6 değişiklik (iş bitince `Ctrl + Z` ile geri alın):

| # | Jüri İsteği | Dosya ve Doğrulanmış Satır | Ne Değiştirilir & Hızlı Doğrulama Komutu |
|---|---|---|---|
| **1** | "Bebek fide atlama eşiğini artır (`%1 → %5`)" | `src/m01/preprocessing.py` satır **`32`** | `min_plant_area_ratio: float = 0.01` → `0.05`. Komut: `.\.venv\Scripts\python.exe scripts/run_week5_mvp.py --engine farneback --ver-pairs 4 --out-dir outputs/canli_demo` → atlanan erken fide adım sayısının anında arttığı görülür. |
| **2** | "`ADR-01` sınır erozyonunu kapat (`2 px → 0`)" | `src/m01/preprocessing.py` satır **`33`** | `boundary_erosion_px: int = 2` → `0`. Komut: `.\.venv\Scripts\pytest.exe tests/test_m01_pipeline.py -q` veya `scripts/evaluate_m01_week3_adr_proofs.py` → yaprak-toprak sınır hatasının yükseldiği görülür. |
| **3** | "Yumuşak toprak nötrlemeyi kapat (`True → False`)" | `scripts/run_week5_mvp.py` satır **`184`** | `pre_flow_roi_isolation=True` → `False`. Komut: `scripts/run_week5_mvp.py --engine farneback --ver-pairs 4 --out-dir outputs/canli_demo` → `TVL1Engine` diverjans `MAE` hatasının `%0.8–%1.3` bandından yukarı fırladığı canlı kanıtlanır. |
| **4** | "Karanlık kare reddi eşiğini sıkılaştır (`15 → 90`)" | `src/m01/preprocessing.py` satır **`30`** | `min_brightness: float = 15.0` → `90.0`. Komut: `.\.venv\Scripts\pytest.exe tests/test_m01_capraz_sinan.py -q` → loş/gölgeli karelerin `ERR_INVALID_FRAME` ile reddedildiği anında görülür. |
| **5** | "`T-VER-01`'e yeni bir büyüme oranı (`%8`) ekle" | `tests/test_t_ver_01_simulator.py` satır **`62`** | `@pytest.mark.parametrize` listesine `(0.04, 0.08)` ekle. Komut: `.\.venv\Scripts\pytest.exe tests/test_t_ver_01_simulator.py -k centroid_drift -v` → `0.04-0.08 PASSED` 2 saniyede doğrulanır. |
| **6** | "Şu dışarıdaki fotoğraf klasörünü / `.mp4` videoyu şimdi test et" | `scripts/import_external_plant_data.py` | Komut: `.\.venv\Scripts\python.exe scripts/import_external_plant_data.py --input <YOL> --out-dir data/processed/external_custom/juri_test --dt-hours 1.0 --run-check` → ardından `PC GUI v2`'den `Klasör Seç` ile anında açılır. |

---

## 5. Olası Jüri Soruları ve Kısa Net Cevaplar

- **"Ahmet Eren'in ablasyon tablosuyla senin Tablo 6.2 ablasyonun neden farklı sayılar veriyor?"**
  İkisi birbirini tamamlıyor. Benim Tablo 6.2 ablasyonum gerçek Aberystwyth yaprak dokusu ve gerçek 4B KOMATSUNA derinliği üzerinde `B1–B4` katkısını ölçüyor (`ABL-4: EPE 0.530 px, MAE %4.39, 4B MAE %1.08`). Ahmet Eren'in Hafta 8 bileşen deneyi ise `48` zorlu prosedürel çiftte (`gölge, parlama, örtüşme` dahil) `M01 → M02 → M03` zincirinin tamamını ölçüyor (`TAM: ortanca %5.6`). İki deney de aynı sonucu kanıtlıyor: ışık normalizasyonu (`B2`) olmadan `TV-L1` çöküyor, bileşenler birleşince hata dramatik düşüyor.
- **"Sinan'ın mısır `F1 = 0.86` sonucu ile senin `KOMATSUNA F1 = 0.9508` sonucun çelişiyor mu?"**
  Hayır, birbirini destekliyor. Sinan'ın Deneme 3 mısır verisinde kuraklık sonrası yalnızca 2–3 gün ve toplam `7` aralık var; güvenilir merkez `2–3` çiftinde `F1 = 1.00`, kenar `4–1` çiftindeki tek bir erken uyarı 7 aralıkta ortalamayı `0.86`'ya çekiyor. `KOMATSUNA 4B` (`F1 = 0.9508, +56 sa`) ve `Trial 001` mısır (`+6 gün`) sonuçları ile 2-fazlı harici NPEC Kinoa (`Pasto` & `Bastille`: Faz 1 sağlıklı büyümede `0` kalıcı alarm → Faz 2 kuraklıkta kalıcı alarm) ve sulama sonrası canlanan *Fittonia* (`TV-L1: 0` yanlış alarm) `F04`'ün güçlü kanıtını tamamlıyor.
- **"En iyi akış motoru hangisi: `TV-L1`, `Farnebäck` mi, `R03 DIS` mi?"**
  Veri özelliğine bağlı. Yüksek çözünürlüklü dokulu yapraklarda (`Aberystwyth` ve sentetik) ve yoğun örtüşmede `TV-L1` (`+ R06`) en kararlı; CPU hızında `R03 DIS` `~2.4×` hızlı; düşük çözünürlüklü düz yapraklı `KOMATSUNA`'da (`190×166 px`) ise Ahmet Eren'in kanıtladığı üzere `Farnebäck (TAM)` daha yüksek maske taşıma `IoU`'su (`0.923` vs `0.880`) veriyor. Bu yüzden `PC GUI v2` üç motoru da tek tıkla sunuyor.
- **"Neden `Streamlit / PyQt6` yerine `Tkinter` + `stdlib_PPM_P6` seçtiniz?"**
  Harici tarayıcı/sunucu veya ağır Qt kurulumu olmadan Python standart kütüphanesiyle her Windows savunma bilgisayarında sıfır bağımlılıkla açılması ve `DesktopAnalysisSession` üzerinden CLI ile `%100 SHA-256` determinizm garanti etmesi için (`PIL p95 = 20.20 ms`, `PPM P6 p95 = 27.12 ms ≤ 200 ms`).
- **"`komatsuna_p01` test `mIoU = 0.9133` neden `0.92` altında kaldı, neden düzeltmediniz?"**
  Bilimsel dürüstlük ve veri sızıntısını önlemek için. `p01` sol kenarında yeşil hidroponik su borusu var; `test` kümesine bakıp özel kural yazsaydık *test leakage* olurdu. Birleşik `test mIoU = 0.9306 ≥ 0.92` ile `F01` zaten geçiyor.
- **"9. haftada yakaladığınız yetim `mask_0006.png` hatası neydi?"**
  `write_standard_plant_sequence` hedef klasördeki eski dönüştürme dosyalarını silmeden üzerine yazıyordu; eski 7-karelik koşudan kalan akşam `mask_0006.png`, yeni 9-karelik sabah `rgb_0006.png` ile eşleşmişti. Klasör temizliği ve regresyon testi eklenince `Aberystwyth test mIoU` `0.8971 → 0.9364` oldu.

---

## 6. Haftalık 4 Temel Mühendislik Sorusu (Bölüm 8.3 — 10. Hafta)

1. **Çözülen Teknik Problem:** (a) Projedeki 4 uluslararası benchmark grubundan tamamen bağımsız `24` günlük 2-fazlı Wageningen NPEC *Chenopodium quinoa* (`2022-12-23 .. 2023-01-15`: önce sağlıklı büyüme, sonra kuruma) ve Wikimedia Commons *Fittonia albivenis* (`3.5 sa` sulama sonrası turgor canlanması) serilerinde dağılım-dışı (*out-of-distribution*) doğrulama + genel amaçlı fotoğraf/video içe aktarıcı (`import_external_plant_data.py`) geliştirilmesi; (b) üç ekip üyesinin (`M01`, `M02`, `M03–M04`) tüm 10 haftalık mühendislik kanıtlarını birleştiren `12–18` sayfalık Birleştirilmiş Final Teknik Raporunun (`.md` + `.pdf`) ve bireysel 10. hafta canlı savunma paketinin hazırlanması.
2. **Tasarım Kararı ve Gerekçesi:** (a) Harici veri aktarıcısında EXIF/dosya adı zaman ayrıştırması + otomatik `Δt` çıkarımı seçilerek jüri tarafından verilecek herhangi bir ham fotoğraf klasörü veya `.mp4/.ogv` videosunun tek komutla `M01` şemasına girmesi sağlandı; (b) Birleştirilmiş Final Teknik Raporu için ekip arkadaşlarının kendi dosyalarına dokunmadan `docs/Birlestirilmis_Final_Teknik_Raporu.md` ve tekrarlanabilir `scripts/build_final_report_pdf.py` PDF üretim hattı kuruldu.
3. **Doğrulama Kanıtı:** Harici 2-fazlı NPEC Kinoa çiftlerinde `6/6` motor-çift kombinasyonunda `%100 CLI == GUI SHA-256`, `%98.96 – %99.59` Green uyumu, Faz 1 sağlıklı büyümede `0` kalıcı alarm, Faz 2 kuraklıkta `TV-L1` ile `Pasto` (`288 sa`, `Φ=3.82`, sararma zirvesinden önce) ve `Bastille` (`528 sa`, `Φ=12.68`) alarmları, sağlıklı kontrollerde ve *Fittonia* sulama canlanmasında `TV-L1` ile `0` yanlış kalıcı alarm (`8/8` toplam harici `SHA-256 = %100`) doğrulandı; tüm depo `pytest` koşusu (`0` hata) ve `12–18` sayfalık final PDF görsel olarak doğrulandı.
4. **Canlı Savunma Riski ve Hazır B-Planı:** Savunma anında canlı ağ bağlantısı olmaması veya jüri bilgisayarında kütüphane eksikliği yaşanması en olası risktir. **Hazır B-Planı:** Tüm benchmark ve harici NPEC Kinoa serileri yerel diskte önceden doğrulanmış durumdadır (`outputs/` ve `docs/gorseller_final/`); `PC GUI v2` internetsiz ve Pillow'suz (`stdlib_PPM_P6`) ortamda dahi çalışır.
