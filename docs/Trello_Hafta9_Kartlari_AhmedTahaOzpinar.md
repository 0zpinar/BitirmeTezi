# Trello Hafta 9 İş Kartları, AI Kullanım Kaydı ve Haftalık Rapor — Ahmed Taha Özpınar

> **Çalışma ve Trello Kuralları Hatırlatması:**
> 1. Kendi kartlarınızı, checklist işaretlemelerinizi ve yorumlarınızı **yalnızca kendi Trello hesabınızla (`Ahmed Taha Özpınar`)** girin.
> 2. `## Kart Bilgileri` bloğundaki satır adlarını ve sırasını **kesinlikle değiştirmeyin**.
> 3. İş bittiğinde kartı önce `İncelemede / Test` listesine taşıyın; **Ahmet Eren Aktaş** veya **Sinan Kabak** kontrol edip onay yorumu yazdıktan sonra `Tamamlandı` listesine alın. (Aynı şekilde Ahmet Eren Aktaş'ın `PR #14` Hafta 9 `KOMATSUNA` gerçek veri / sonuç tabloları ve Sinan Kabak'ın Hafta 9 kartlarına da `İncelemede / Test` listesinde inceleme ve onay yorumu yazmayı unutmayın.)
> 4. `outputs/` klasörü `.gitignore` içinde olduğu için `outputs/week9_gui_acceptance/` altındaki görsel ve veri çıktılarını (`week9_pc_gui_v2_dressed_dashboard.png`, `week9_acceptance_and_latency_summary.png`, `week9_acceptance_and_gui_report.json`, `week9_f01_q02_acceptance_matrix.csv`, `week9_multi_engine_comparison.csv`) **İş Kartı 2'ye doğrudan Ek (Attachment)** olarak yükleyin.
> 5. Hafta sonunda board'u **`Print, export and share -> Export as JSON`** ile dışa aktarıp `GrupNo_Hafta9.json` adıyla teslim edin.

---

## 1. Ahmed Taha Özpınar — Hafta 9 İş Kartları

### İş Kartı 1 (Hafta 9)
- **Kart Başlığı:** `[Geliştirme] M01 dizi-içi bozuk kare yalıtımı, yetim maske düzeltmesi, NGB/odak bulanıklığı tanısı ve 1024px HD LUT-piramit hızlandırması`
- **Etiketler:** `Geliştirme`, `Test`, `AI: Kod`, `AI: Araştırma`, `Öncelik: Yüksek`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kart Bilgileri
Hafta: 9
Sorumlu: Ahmed Taha Özpınar
Katkı Verenler: -
Tahmini Süre (saat): 6
Gerçek Süre (saat): 7
AI Kullanıldı: Evet
AI Aracı: Gemini
AI Katkı Oranı: %26-50
Kanıt Linki: https://github.com/0zpinar/BitirmeTezi/commit/<HAFTA9_COMMIT_1>

## Amaç
Rapor Bölüm 3.1 (`F01`, `Q01 <= 1.80 sn/çift`, `Q02` sıfır çökme), Bölüm 4.1 (`M01` Fail-Safe) ve Bölüm 5.3 (`03. Sistem`, `04. Dayanıklılık`) kapsamında; `write_standard_plant_sequence` içindeki yetim maske (`mask_0006.png`) hatasını gidermek, dizi ortasındaki bozuk/aşırı pozlanmış/farklı çözünürlüklü kareleri seriyi çökertmeden yalıtmak, `NGB` (`R=NIR`) mısır profili ile `R03 DIS` motorunu ana `MVP` zaman serisi boru hattına birinci sınıf olarak entegre etmek ve `< 768 px` çıktıların `SHA-256` özetlerini bit-bit koruyarak `1024×1024` HD karelerde `Q01` gecikme bütçesini sağlamak.

## Yapılacaklar
- `src/m01/schema.py` içinde `write_standard_plant_sequence` fonksiyonuna yazım öncesi eski yetim (`stale`) `rgb_*.png`, `depth_*.png` ve `mask_*.png` dosyalarını temizleme adımını eklemek ve `Aberystwyth` dönüştürmesini yineleyerek `F01` `test mIoU` regresyonunu gidermek
- `src/m01/preprocessing.py` içine LED aşırı pozlama reddi (`max_brightness = 248.0`, `max_saturation_ratio = 0.85` -> `ERR_INVALID_FRAME`), `Laplacian` varyansı tabanlı kamera odak kayması tanısı (`blur_warning_laplacian_var = 12.0`, `blur_warning`) ve `camera_mode = "NGB"` (`segment_ngb_maize_roi` + `align_sideview_top_shelf_subpixel` `R05`) yönlendirmesini kodlamak
- `src/m01/depth_anchoring.py` içinde `PlantSequenceLoader.iter_pairs()` geriye dönük sözleşmesini bozmadan `run_m01_timeseries(..., isolate_corrupt_frames=True, max_input_dim=...)` çift-bazlı hata yalıtımını (`ERR_CORRUPT_INPUT`, `ERR_INVALID_FRAME`, `ERR_RESOLUTION_MISMATCH`) kurmak
- `src/m01/preprocessing.py` ve `src/verification/mvp_pipeline.py` içinde yalnızca `>= 768 px` HD karelere izole edilen `256×3` `LUT` aydınlatma normalizasyonu, `0.5x` ROI/mesafe-dönüşümü hızlandırması ve birinci sınıf `flow_method="r03_dis"` (`R03DisOpticalFlowEngine`) desteğini eklemek

## Nasıl Yapıldı
9. hafta kabul koşusu sırasında `Aberystwyth test mIoU` değerinin beklenmedik biçimde `0.8971`'e düştüğü fark edildi; kök neden incelendiğinde `write_standard_plant_sequence` fonksiyonunun eski 7-karelik (`30.11.2026`) dönüştürmeden kalan akşam saatli `mask_0006.png` dosyasını silmeden yeni 9-karelik (`10.12.2026`) dönüştürmedeki sabah saatli `rgb_0006.png` karesiyle yanlış eşleştirdiği ortaya çıktı. Yazım öncesinde `rgb_*.png`, `depth_*.png` ve `mask_*.png` dosyalarını temizleyen düzeltme eklendikten ve `Aberystwyth` dönüştürmesi yinelendikten sonra `Aberystwyth test mIoU = 0.9364` (`dev = 0.9419`, `val = 0.9507`) ve birleşik ayrılmış `test mIoU = 0.9306 >= 0.92` (gama `1.38` sapması `%0.178 <= %5.0`) değerine dönüldü. `Q02` dizi-içi dayanıklılık için `run_m01_timeseries` içinde kare çifti okuma/işleme adımı `isolate_corrupt_frames=True` ile çift-bazlı `try/except` korumasına alındı; böylece dizi ortasındaki `0`-bayt/bozuk PNG (`ERR_CORRUPT_INPUT`), gece karanlığı veya LED patlaması (`ERR_INVALID_FRAME`) ve farklı çözünürlüklü kare (`ERR_RESOLUTION_MISMATCH`) seriyi kesmeden `skipped_steps` kaydına alınırken geriye dönük `PlantSequenceLoader.iter_pairs()` sözleşmesi korundu. `Q01` (`1024×1024` HD `p95 <= 1.80 sn`) kısıtı için `4x` alt-örneklemle kestirilen gama/afin eşitlemesi `256×3` `uint8` `LUT` ile uygulandı ve ROI/dış-uzatma mesafe dönüşümü yalnızca `max(H, W) >= 768` dalında `0.5x` piramitle hızlandırıldı; böylece `Intel Core i7-13700HX` üzerinde 3 motorun tamamı bütçe altında kaldı (`Farnebäck p95 = 1.224 sn`, `TV-L1 p95 = 1.201 sn`, `R03 DIS p95 = 1.246 sn <= 1.80 sn`) ve `< 768 px` verilerdeki Hafta 8 `TV-L1` JSON/CSV `SHA-256` özetleri (`ba326441...` / `2ac344b5...`) bit-bit korundu.

## AI Kullanımı
Kullanıldı mı: Evet
Hangi araç: Gemini
Ne için kullanıldı: `M01` zaman serisinde dizi ortası bozuk/aşırı pozlanmış karelerin seriyi kesmeden nasıl yalıtılacağının, `Laplacian` varyansıyla odak kayması tanısının ve `1024×1024` HD kareler için `256` girişli `LUT` + `0.5x` piramit hızlandırmasının nasıl yapılacağının sorulması.
Neden kullanıldı: `< 768 px` benchmark çıktılarının deterministik `SHA-256` özetlerini bozmadan `Q01 <= 1.80 sn` kısıtını ve `Q02` sıfır çökme dayanıklılığını sağlamak için.
AI'ın verdiği sonucu nasıl kontrol ettiniz, neyini değiştirdiniz: Yapay zekâya (Gemini) nasıl yapılacağını sordum; yapay zekânın sohbete attığı kodu doğrudan kopyala-yapıştır yapmadan satır satır okuyup mantığını anlayarak kendi modüllerime kendim kodladım. Kendim kodlarken şu dört kritik noktayı bizzat fark edip uyarladım: (1) `Aberystwyth test mIoU` düşüşünün (`0.8971`) algoritmadan değil `write_standard_plant_sequence` içindeki yetim `mask_0006.png` dosyasından kaynaklandığını kök neden analiziyle bulup yazım öncesi dosya temizliğini ekledim (`test mIoU = 0.9364`), (2) `LUT` ve `0.5x` piramit hızlandırmasını tüm çözünürlüklere uygulamak yerine yalnızca `>= 768 px` HD dalına izole ederek `< 768 px` verilerde Hafta 8 `SHA-256` özetlerinin (`ba326441...`) bit-bit korunmasını sağladım, (3) mevcut birim testlerini kırmamak için `PlantSequenceLoader.iter_pairs()` davranışını değiştirmeyip çift-bazlı `CorruptInputError` yalıtımını `run_m01_timeseries(..., isolate_corrupt_frames=True)` katmanında kurdum, (4) `test_m01_mid_sequence_fault_isolation_overexposure_and_blur_diagnostics` testiyle doğruladım.
Ayrıntılı kayıt: (AI Kullanım Kaydı listesindeki "[AI] Hafta 9 - Gemini - M01 Hata Yalıtımı, Giydirilmiş PC GUI v2 ve Eşzamanlı F01-Q02 Kabul Doğrulaması" kartının linki)

## Sonuç ve Kanıt
- Kod dosyaları: `src/m01/schema.py`, `src/m01/preprocessing.py`, `src/m01/depth_anchoring.py`, `src/verification/mvp_pipeline.py`
- Doğrulama sonucu: Birleşik ayrılmış `test mIoU = 0.9306 >= 0.92` (`Aberystwyth = 0.9364`, `KOMATSUNA = 0.9133`), gama `1.38` sapması `%0.178 <= %5.0`; `1024×1024` `Q01 p95`: `Farnebäck = 1.224 sn`, `TV-L1 = 1.201 sn`, `R03 DIS = 1.246 sn <= 1.80 sn`; `< 768 px` Hafta 8 `TV-L1` `SHA-256` özeti (`ba326441...`) `%100` korundu.
```

---

### İş Kartı 2 (Hafta 9)
- **Kart Başlığı:** `[Test] Giydirilmiş 4-grup / 3-motor Tkinter PC GUI v2, uçtan uca Tk çizim ölçümü, 8-senaryolu stres bataryası ve eşzamanlı F01–Q02 kabul doğrulaması`
- **Etiketler:** `Test`, `Geliştirme`, `Analiz-Tasarım`, `Dokümantasyon`, `AI: Kod`, `AI: Araştırma`, `AI: Metin`, `Öncelik: Yüksek`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kart Bilgileri
Hafta: 9
Sorumlu: Ahmed Taha Özpınar
Katkı Verenler: Ahmet Eren Aktaş (%10), Sinan Kabak (%10)
Tahmini Süre (saat): 7
Gerçek Süre (saat): 8
AI Kullanıldı: Evet
AI Aracı: Gemini
AI Katkı Oranı: %26-50
Kanıt Linki: https://github.com/0zpinar/BitirmeTezi/commit/<HAFTA9_COMMIT_2>

## Amaç
Rapor Bölüm 3.1 (`F01–F05`, `Q01–Q02`), Bölüm 5.3 (`03. Sistem`, `04. Dayanıklılık`, `05. Kabul Testi`) ve Bölüm 8.2–8.3 (**8–9. Hafta Kilometre Taşı 2. & Tamamlayıcı İterasyonu**) kapsamında; 8. hafta masaüstü arayüzünü 4 uluslararası benchmark grubu (`6` hazır seri; gerçek `NGB` yan-görünüm mısır ve `ChronoRoot 2.0 NIR` dahil) ve 3 akış motoruyla (`Farnebäck`, `TV-L1`, `R03 DIS`) çalışan giydirilmiş `PC GUI v2` sürümüne yükseltmek, 8. haftadaki dürüstlük notunu kapatarak gerçek uçtan uca `Tkinter` pencere çizim gecikmesini (`PIL.ImageTk` ve `Pillow`'suz `stdlib_PPM_P6`) ölçmek, `8` senaryolu beklenmedik girdi stres bataryası ile `M01–M04` ekip sözleşme duman testini koşturmak ve ayrılmış `test` bölmelerinde tüm `F01–Q02` kabul kapılarını eşzamanlı doğrulamak.

## Yapılacaklar
- `src/verification/week8_pc_gui_session.py` içine 4 benchmark grubu otomatik modalite çözücüsü (`_resolve_sequence_profile`: `RGB`, `4B RGB-D`, `NGB` yan-görünüm mısır, `ChronoRoot NIR`) ile B-spline Green konturu, akış vektörleri, dikey `TURBO` renk barlı 4B diverjans ve çift-eksenli büyüme + `Φ_stres(t)` erken stres grafiğini (`1.65` alarm çizgisi + `>= 6 sa` gece boşluğu şeridi) çizen giydirilmiş 4-panel ekranını eklemek
- `src/verification/week9_pc_gui_and_acceptance.py` ve `scripts/launch_week9_pc_gui.py` içinde `2` sekmeli `ttk.Notebook` tabanlı `launch_dressed_tkinter_pc_gui_v2` arayüzünü (Sekme 1: `6` hazır seri, KPI kartları, Play/Pause + `←/→`, canlı çizim ms rozeti; Sekme 2: canlı 3-motor `Treeview` karşılaştırma ve şeffaf `skipped_steps` tablosu), `rgb_array_to_tk_photoimage` (`PIL.ImageTk` + sıfır-bağımlılıklı `stdlib_PPM_P6` geri dönüşü) ve `benchmark_tkinter_end_to_end_render_latency` ölçümünü kodlamak
- `run_unexpected_input_stress_battery` (`S1..S8`), ekip arkadaşlarının dosyalarına (`src/m02/`, `src/m03/`, `src/m04/base.py`) dokunmadan resmi sözleşmeleri sınayan `run_team_contract_integration_smoke_suite` (`M01 <-> M02 <-> M03 <-> M04`) ve `evaluate_simultaneous_f01_q02_acceptance_gate` (`F01–F05` & `Q01–Q02`) fonksiyonlarını yazmak
- `scripts/evaluate_week9_acceptance_and_stress.py`, `tests/test_week9_gui_and_acceptance.py`, `src/verification/__init__.py`, `docs/Hafta9_Etkilesimli_GUI_Kabul_ve_Stres_Testi_Raporu.md` ve `README.md` teslimatlarını tamamlamak

## Nasıl Yapıldı
Masaüstü oturumu 4 uluslararası benchmark grubunun tamamını otomatik tanıyacak biçimde (`RGB`, `4B RGB-D`, `Zenodo 10991581 NGB` yan-görünüm mısır, `ChronoRoot 2.0 NIR` `max_input_dim=656` / `min_plant_area_ratio=0.001`) yükseltildi. `komatsuna_p01` (`seed = 42`, `51` geçerli / `8` atlanan adım) üzerinde 3 akış motorunda da `CLI == GUI` `%100 SHA-256` eşliği doğrulandı (`Farnebäck`: `6d363148...` Green `%99.12`; `TV-L1`: `ba326441...` Green `%99.35`, Hafta 8 özetiyle bit-bit özdeş; `R03 DIS`: `e0c87749...` Green `%99.37`) ve 4 benchmark grubundaki tüm hazır serilerde (`Grup1_Aberystwyth_RGB` `%96.47`, `Grup2_KOMATSUNA_4D_Drought` `%99.02` & zirve `Φ_stres = 3.2645 > 1.65`, `Grup3_Maize_NGB_Real` `%98.49`, `Grup3_OPPD_Drought` `%98.85`, `Grup4_ChronoRoot_NIR` `%99.12`) `%100 SHA-256` eşliği alındı. 8. haftadaki önbellek-çizim ayrımı notu gerçek bir `tk.Tk` penceresinde `40` önbellekli kare / `80` geçiş üzerinde uçtan uca ölçülerek kapatıldı: önbellek erişimi `p95 = 0.0973 ms`, `PIL.ImageTk` uçtan uca widget çizimi **`p95 = 20.20 ms`** (`max = 20.75 ms <= 200 ms`, ~`10x` altında) ve `Pillow`'suz `stdlib_PPM_P6` geri dönüşü **`p95 = 27.12 ms`** (`max = 40.57 ms <= 200 ms`, ~`7.4x` altında) ölçüldü. `8` senaryolu beklenmedik girdi stres bataryasında (`S1` eksik `timestamps.csv`, `S2` dizi ortası `0`-bayt/bozuk PNG, `S3` karanlık + LED patlaması `254`, `S4` karışık zaman damgası + `6.25 sa` boşluk + `24 sa` eş-faz, `S5` dizi ortası boyut uyuşmazlığı, `S6` kare olmayan `RGB-D` + delikler, `S7` ağır odak kayması `Laplacian var = 1.072 < 12.0` + yosun reddi, `S8` `NaN/Inf` güvenlik duvarı) **`8/8` senaryo `0` çökmeyle geçti**. Ekip arkadaşlarının dosyalarına dokunulmadan `M01 <-> M02 <-> M03 <-> M04` sözleşme duman testi **`6/6 GEÇTİ`** (`m03.stres` büyüme alarmı `3.` gün < renk alarmı `5.` gün, `ADR-02` `k = 2`). Ayrılmış `test` bölmelerinde `7/7` (`F01–F05`, `Q01–Q02`) kabul kapısının tamamı eşzamanlı geçti (`all_gates_passed = true`); şeffaf sınır vakaları (`komatsuna_p01` yeşil boru `0.9133`, `komatsuna_p03` Hafta 7 `R06` doygunluk `F1 = 0.8158` / `5` kontrol uyarısı, `ChronoRoot rpi7_cam3` düşük alanlı `2` adım) gizlenmeden raporlandı.

## AI Kullanımı
Kullanıldı mı: Evet
Hangi araç: Gemini
Ne için kullanıldı: `2` sekmeli `ttk.Notebook` masaüstü arayüz düzeninin, `Pillow` bulunmayan ortamlar için ikili `PPM (P6)` `tk.PhotoImage` aktarıcısının, gerçek `tk.Tk` penceresinde uçtan uca widget çizim gecikmesi ölçümünün ve `8` senaryolu stres / `F01–Q02` kabul koşucusunun nasıl yapılacağının sorulması.
Neden kullanıldı: 8. haftadaki önbellek-çizim ayrımı notunu uçtan uca gerçek `Tkinter` ölçümüyle kapatmak, 4 benchmark grubu ile 3 akış motorunu tek masaüstü arayüzünde toplamak ve savunma öncesi tüm `F01–Q02` kapılarını tek komutla doğrulamak için.
AI'ın verdiği sonucu nasıl kontrol ettiniz, neyini değiştirdiniz: Yapay zekâya (Gemini) nasıl yapılacağını sordum; yapay zekânın sohbete attığı kodu doğrudan kopyala-yapıştır yapmadan satır satır okuyup anlayarak kendim kodladım. Kendim kodlarken şu önemli detayları bizzat fark edip uyarladım: (1) `Tkinter` içinde `PhotoImage` yerel değişkende bırakıldığında Python çöp toplayıcısının (GC) görüntüyü silip paneli boş bıraktığını görerek kalıcı referans tutucu (`tk_img_ref["photo"]`) ekledim ve ilk soğuk pencere açılış yükünü ayırmak için `1` ısınma karesinden sonra `root.update_idletasks() + root.update()` ile gerçek çizim süresini ölçtüm (`PIL p95 = 20.20 ms`, `PPM P6 p95 = 27.12 ms`), (2) GUI'de opsiyonel kontrol bitkisi seçildiğinde çizilen çift-eksenli `Φ_stres(t)` eğrisinin kanonik JSON/CSV çıktısını değiştirip `CLI == GUI SHA-256` eşliğini bozmaması için stres özetini görsel oturum katmanında ayırdım (`3` motor ve `4` grupta `%100 SHA-256` eşliği), (3) ekip arkadaşlarının dosyalarına (`src/m02/`, `src/m03/`, `src/m04/base.py`) hiç dokunmadan resmi sözleşmeler üzerinden `6/6` entegrasyon duman testini, `launch_week9_pc_gui.py --headless-smoke` komutunu ve `tests/test_week9_gui_and_acceptance.py` (`5/5 passed`, tüm yerel depo `118/118 passed`) testlerini çalıştırarak doğruladım.
Ayrıntılı kayıt: (AI Kullanım Kaydı listesindeki "[AI] Hafta 9 - Gemini - M01 Hata Yalıtımı, Giydirilmiş PC GUI v2 ve Eşzamanlı F01-Q02 Kabul Doğrulaması" kartının linki)

## Sonuç ve Kanıt
- Kod ve dokümanlar: `src/verification/week8_pc_gui_session.py`, `src/verification/week9_pc_gui_and_acceptance.py`, `src/verification/__init__.py`, `scripts/launch_week9_pc_gui.py`, `scripts/evaluate_week9_acceptance_and_stress.py`, `tests/test_week9_gui_and_acceptance.py`, `docs/Hafta9_Etkilesimli_GUI_Kabul_ve_Stres_Testi_Raporu.md`, `README.md`
- Eklenen görsel ve veri kanıtları: `outputs/week9_gui_acceptance/week9_pc_gui_v2_dressed_dashboard.png`, `week9_acceptance_and_latency_summary.png`, `week9_acceptance_and_gui_report.json`, `week9_f01_q02_acceptance_matrix.csv`, `week9_multi_engine_comparison.csv`
- Test sonucu: `7/7` (`F01–F05`, `Q01–Q02`) kabul kapısı geçti (`all_gates_passed = true`), `8/8` stres senaryosu (`0` çökme), `6/6` ekip `M01–M04` sözleşme duman testi, `launch_week9_pc_gui.py --headless-smoke` (`EXIT=0`), `tests/test_week9_gui_and_acceptance.py` (`5/5 passed`), yerel depo `.\.venv\Scripts\pytest.exe` (`118/118 passed`).
```

---

## 2. `AI Kullanım Kaydı` Listesine Açılacak Ayrı AI Kartı (Hafta 9 — Bölüm 7)

> **Kullanıcıya Not:** Trello'ya girerken aşağıdaki `AI'a ne sordunuz` maddelerini gerçekte yazdığınız prompt metinleriyle karşılaştırıp güncelleyin ve `<BURAYA_GEMINI_PAYLASIM_LINKI>` alanına Gemini konuşmanızın paylaşım linkini ekleyin.

- **Kart Başlığı:** `[AI] Hafta 9 - Gemini - M01 Hata Yalıtımı, Giydirilmiş PC GUI v2 ve Eşzamanlı F01-Q02 Kabul Doğrulaması`
- **Etiketler:** `AI: Kod`, `AI: Araştırma`, `AI: Metin`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kim kullandı
Ahmed Taha Özpınar

## Hangi iş için
- [Geliştirme] M01 dizi-içi bozuk kare yalıtımı, yetim maske düzeltmesi, NGB/odak bulanıklığı tanısı ve 1024px HD LUT-piramit hızlandırması
- [Test] Giydirilmiş 4-grup / 3-motor Tkinter PC GUI v2, uçtan uca Tk çizim ölçümü, 8-senaryolu stres bataryası ve eşzamanlı F01–Q02 kabul doğrulaması

## Hangi araç
Gemini

## Neden AI kullandınız
Dizi ortasındaki bozuk/aşırı pozlanmış karelerin seriyi kesmeden nasıl yalıtılacağını, `< 768 px` çıktıları bozmadan `1024×1024` HD karelerin `LUT` ve piramit ile nasıl hızlandırılacağını, `Pillow`'suz sistemler için ikili `PPM (P6)` `Tkinter` görüntü aktarımını ve gerçek `tk.Tk` widget çizim gecikmesi ölçümünün nasıl kurulacağını öğrenip kendi ellerimle projeye kodlamak için kullandım.

## AI'a ne sordunuz
1. `M01` zaman serisinde dizi ortasında `0`-bayt bozuk PNG, LED aşırı pozlama (`>= 248`) veya çözünürlük uyuşmazlığı geldiğinde mevcut `iter_pairs()` sözleşmesini bozmadan kalan geçerli kareler nasıl güvenle işlenir ve odak bulanıklığı `Laplacian` varyansıyla nasıl tanılanır?
2. `1024×1024` HD karelerde `M01 -> M02 -> M03` gecikmesi `Q01 <= 1.80 sn` altına indirilirken `< 768 px` verilerdeki mevcut `SHA-256` özetleri bit-bit nasıl korunur?
3. `Tkinter` arayüzünde `Pillow` kurulu olmadığında saf Python ile `PPM (P6)` üzerinden `tk.PhotoImage` nasıl oluşturulur ve önbellek okumasının ötesinde gerçek `Tkinter` widget ekrana çizim gecikmesi (`<= 200 ms`) nasıl ölçülür?
4. `4` uluslararası benchmark grubu (`RGB`, `4B RGB-D`, `NGB` mısır, `ChronoRoot NIR`), `3` akış motoru, `8` beklenmedik girdi senaryosu ve `F01–Q02` kabul kapıları tek bir deterministik doğrulama çatısında nasıl birleştirilir?

Konuşma paylaşım linki: <BURAYA_GEMINI_PAYLASIM_LINKI>

## AI ne cevap verdi
Çift-bazlı `try/except` yalıtım desenini, `256` girişli `uint8` `LUT` + `0.5x` piramit hızlandırma yöntemini, ikili `PPM (P6)` başlığıyla `tk.PhotoImage(data=..., format="PPM")` kullanımını, gizli `tk.Tk` penceresinde `update_idletasks() + update()` tabanlı çizim ölçümünü ve `2` sekmeli `ttk.Notebook` arayüz kurgusunu açıklayan örnek kodlar sundu.

## Cevabı nasıl kullandınız
- Yapay zekâya (Gemini) ilgili adımların nasıl yapılacağını sordum; yapay zekânın sohbete attığı kodları doğrudan kopyala-yapıştır yapmadan satır satır okuyup mantığını anlayarak kendi ellerimle projeye kodladım.
- Kodu anlayarak kendim yazarken ve gerçek verilerle test ederken şu beş kritik noktayı bizzat fark edip uyarladım:
  1. `Aberystwyth test mIoU` değerinin `0.8971`'e düşmesinin segmentasyondan değil `write_standard_plant_sequence` içindeki eski yetim `mask_0006.png` dosyasından kaynaklandığını bulup yazım öncesi `rgb_*.png / depth_*.png / mask_*.png` temizliğini ekledim (`test mIoU = 0.9364`, birleşik `0.9306 >= 0.92`).
  2. `LUT` ve `0.5x` piramit hızlandırmasını tüm çözünürlüklere uygulamak yerine yalnızca `max(H, W) >= 768` HD dalına izole ederek `< 768 px` verilerde Hafta 8 `TV-L1` `SHA-256` özetlerinin (`ba326441...` / `2ac344b5...`) bit-bit korunmasını sağladım.
  3. Mevcut birim testlerini bozmamak için `PlantSequenceLoader.iter_pairs()` sözleşmesine dokunmayıp çift-bazlı `CorruptInputError` yalıtımını `run_m01_timeseries(..., isolate_corrupt_frames=True)` katmanında kurdum.
  4. `Tkinter` içinde `PhotoImage` nesnesi yerel değişkende kaldığında çöp toplayıcının (GC) görüntüyü sildiğini görerek kalıcı referans tutucu (`tk_img_ref["photo"]`) ekledim ve ilk soğuk pencere açılış gecikmesini ayırmak için `1` ısınma karesinden sonra `update_idletasks() + update()` ile gerçek çizimi ölçtüm (`PIL p95 = 20.20 ms`, `PPM P6 p95 = 27.12 ms`).
  5. GUI'de kontrol bitkisiyle çizilen çift-eksenli `Φ_stres(t)` eğrisinin kanonik JSON/CSV çıktısını değiştirip `CLI == GUI SHA-256` eşliğini bozmaması için stres özetini görsel oturum katmanında ayırdım.

## Doğru olduğunu nasıl kontrol ettiniz
1. `.\.venv\Scripts\python.exe scripts/evaluate_week9_acceptance_and_stress.py` koşularak `7/7` (`F01–F05`, `Q01–Q02`) kabul kapısının tamamının geçtiği (`all_gates_passed = true`), `8/8` stres senaryosunun `0` çökme verdiği ve `6/6` ekip `M01–M04` sözleşme duman testinin geçtiği doğrulandı.
2. `.\.venv\Scripts\python.exe scripts/launch_week9_pc_gui.py --headless-smoke` ile 3 motor `CLI == GUI` `%100 SHA-256` eşliği, 4 veri grubu hazır seri yüklemesi ve uçtan uca `Tkinter` çizim gecikmesi (`PIL p95 = 20.20 ms`, `PPM P6 p95 = 27.12 ms <= 200 ms`) kontrol edildi.
3. `tests/test_week9_gui_and_acceptance.py` (`5/5 passed`) ve tüm yerel depo `.\.venv\Scripts\pytest.exe` (`118/118 passed`) testlerinin tamamının geçtiği doğrulandı.

## Ne öğrendiniz
- Veri dönüştürme betiklerinde hedef klasörde kalan tek bir yetim (`stale`) maske dosyasının bile tüm `test mIoU` değerlendirmesini sessizce bozabildiğini ve idempotent (yeniden yazım öncesi temizlik yapan) çıktı yazımının kritik olduğunu öğrendim.
- Masaüstü arayüz gecikmesinde bellek içi önbellek erişimi (`~0.10 ms`) ile gerçek `Tkinter` `PhotoImage` + widget yeniden çizimi (`~20.20 ms`) arasındaki farkı ayırmanın ve `Pillow` olmadan saf Python `PPM (P6)` ile sıfır-bağımlılıklı geri dönüş kurmanın nasıl çalıştığını öğrendim.
- Yüksek çözünürlüklü (`>= 768 px`) performans iyileştirmelerini çözünürlük eşiğiyle izole ederek hem `Q01` gecikme bütçesini yakalamanın hem de alt çözünürlüklerdeki deterministik `SHA-256` regresyon eşliğini bit-bit korumanın mümkün olduğunu deneyimledim.
```

---

## 3. `Haftalık Raporlar` Listesi İçin Hafta 9 Raporu Taslağı (Bölüm 8)

- **Kart Başlığı:** `Hafta 9 Raporu (GG.AA - GG.AA)` *(Akademik takvim tarih aralığını yazın)*

```markdown
## Bu hafta ne yaptık
8–9. hafta kilometre taşının ikinci ve tamamlayıcı iterasyonu kapsamında; `M01` dizi-içi bozuk/aşırı pozlanmış kare yalıtımı, yetim maske (`mask_0006.png`) düzeltmesi (`test mIoU = 0.9306 >= 0.92`) ve `1024×1024` HD `Q01` hızlandırması (`1.20–1.25 sn <= 1.80 sn`) tamamlandı. Masaüstü arayüzü 4 uluslararası benchmark grubu (`6` hazır seri; `NGB` mısır ve `ChronoRoot NIR` dahil) ve 3 akış motorunu (`Farnebäck`, `TV-L1`, `R03 DIS`) destekleyen 2 sekmeli `PC GUI v2` sürümüne taşındı; gerçek uçtan uca `Tkinter` widget çizim süresi (`PIL p95 = 20.20 ms`, `PPM P6 p95 = 27.12 ms <= 200 ms`), `8/8` beklenmedik girdi stres bataryası (`0` çökme), `6/6` ekip `M01–M04` sözleşme duman testi ve eşzamanlı `7/7` (`F01–F05 / Q01–Q02`) kabul kapısı doğrulandı (`118/118 passed`).

## Kim ne yaptı
| Üye | Yaptığı işler (kart linkleri) | Saat | AI kullandı mı |
|---|---|---|---|
| Ahmed Taha Özpınar | M01 dizi-içi hata yalıtımı, yetim maske düzeltmesi ve HD hızlandırma; giydirilmiş 4-grup/3-motor PC GUI v2, uçtan uca Tk çizim ölçümü, 8-senaryolu stres bataryası ve eşzamanlı F01–Q02 kabul doğrulaması (Hafta 9 kart linklerini ekleyin) | 15 | Evet (Gemini) |
| Ahmet Eren Aktaş | (Ahmet Eren'in Hafta 9 KOMATSUNA gerçek veri deneyi ve tek komutla M02 sonuç tabloları / PR #14 kart linklerini ve saatini buraya ekleyin) | - | - |
| Sinan Kabak | (Sinan'ın Hafta 9 kart linklerini ve saatini buraya ekleyin) | - | - |

## Planlayıp yapamadıklarımız ve nedeni
1. 8–9. hafta kilometre taşı kapsamındaki tüm teknik, arayüz, stres ve `F01–Q02` kabul doğrulama hedefleri tamamlanmıştır; GPU/PyTorch bulunmayan CPU ortamı nedeniyle `RAFT` yerine `R03` B-Planı (`DIS`) ve Yöntem A (`TV-L1`) ile devam edilmiş, `komatsuna_p01` sol kenar hidroponik borusu (`0.9133`) ve `ChronoRoot rpi7_cam3` düşük alanlı `2` adım test sızıntısı yapmamak için değiştirilmeden şeffaf biçimde raporlanmıştır.
2. Tüm ekip modüllerinin `12–18` sayfalık **Birleştirilmiş Final Teknik Raporu**'nda toplanması ve canlı jüri savunma provası planlandığı üzere 10. haftaya bırakılmıştır.

## Karşılaştığımız sorunlar ve çözümleri
1. `Aberystwyth test mIoU` değerinin kabul koşusunda `0.8971`'e düşmesi -> `write_standard_plant_sequence` içinde eski 7-karelik koşudan kalan yetim `mask_0006.png` dosyası saptandı; yazım öncesi `rgb_*.png / depth_*.png / mask_*.png` temizliği ve regresyon testi eklenerek `test mIoU = 0.9364` (birleşik `0.9306 >= 0.92`) geri kazanıldı.
2. Dizi ortasındaki `0`-bayt/bozuk PNG, LED aşırı pozlama ve çözünürlük uyuşmazlığının seriyi durdurması -> `run_m01_timeseries(..., isolate_corrupt_frames=True)` ile çift-bazlı hata yalıtımı kuruldu (`8/8` stres senaryosu, `0` çökme).
3. `1024×1024` HD karelerde `Q01 <= 1.80 sn` kısıtının Windows arka plan yükü altında sıkışması -> Yalnızca `>= 768 px` dalına izole edilen `256×3` `LUT` ve `0.5x` piramit hızlandırmasıyla 3 motorda da `1.20–1.25 sn` elde edildi ve `< 768 px` `SHA-256` özetleri bit-bit korundu.
4. 8. haftada ölçülen sürenin yalnızca önbellek erişimini kapsaması -> Gerçek `tk.Tk` penceresinde `PIL.ImageTk` (`p95 = 20.20 ms`) ve `Pillow`'suz `stdlib_PPM_P6` (`p95 = 27.12 ms`) uçtan uca çizim gecikmeleri ölçülüp `<= 200 ms` hedefi doğrulandı.

## Bu haftaki AI kullanımı
`M01` dizi-içi hata yalıtımı, `1024×1024` HD `LUT`/piramit hızlandırması, `Pillow`'suz `PPM (P6)` `Tkinter` çizimi, uçtan uca widget gecikme ölçümü ve 8-senaryolu stres/kabul koşucusunun nasıl yapılacağı Gemini'ye soruldu; yapay zekânın sohbete attığı kodlar kopyala-yapıştır yapılmadan satır satır okuyup anlaşılarak kendim kodlandı, gerçek veri üzerinde saptanan yetim maske, GC referans ve `SHA-256` izole etme sorunları bizzat düzeltilip testlerle doğrulandı.

## Gelecek hafta ne yapacağız
- **10. Hafta Final Teslimi ve Canlı Savunma:** `Ahmed Taha Özpınar`, `Ahmet Eren Aktaş` ve `Sinan Kabak`'ın tüm modül, ablasyon ve deney bulgularının `12–18` sayfalık **Birleştirilmiş Final Teknik Raporu**'nda birleştirilmesi, canlı `PC GUI v2` demo ve sunum provası, GitHub/Trello kanıt linklerinin son kontrolü ve `GrupNo_Hafta10.json` final board dışa aktarımı tamamlanacak.
```

---

## 4. Hafta 9 İş Kartlarını Commit ve Pushlamak İçin Komutlar

> **Senkronizasyon Notu:** Yerel `main` dalı GitHub `origin/main` (`PR #8..#14`) ile zaten güncellendi; bu yüzden yeniden `git stash` yapmanıza gerek yoktur. Trello'da Hafta 9'un iki iş kartını açtıktan sonra aşağıdaki `#20` ve `#21` numaralarını **Trello kart URL'lerinizin sonundaki gerçek kart numaralarıyla (`#<KART_NO>`)** değiştirip sırayla çalıştırın.

```powershell
# --- 0. (İSTEĞE BAĞLI) EKİP PR'LARI DAHİL TÜM TESTLERİN GEÇTİĞİNİ DOĞRULAYIN ---
.\.venv\Scripts\pytest.exe -q

# --- HAFTA 9 / İŞ KARTI 1 PUSH (main — Bağımsız M01 & MVP Çekirdeği) ---
git add src/m01/schema.py src/m01/preprocessing.py src/m01/depth_anchoring.py src/verification/mvp_pipeline.py
git commit -m "[AI] #20 M01 dizi-ici bozuk kare yalitimi, yetim maske duzeltmesi ve 1024px HD hizlandirma eklendi"
git push origin main
Write-Output "Hafta 9 Kart 1 Kanit Linki: https://github.com/0zpinar/BitirmeTezi/commit/$(git rev-parse HEAD)"

# --- HAFTA 9 / İŞ KARTI 2 PUSH (main — PC GUI v2, Uçtan Uca Tk Çizim, Stres & F01-Q02 Kabul) ---
git add src/verification/week8_pc_gui_session.py src/verification/week9_pc_gui_and_acceptance.py src/verification/__init__.py scripts/launch_week9_pc_gui.py scripts/evaluate_week9_acceptance_and_stress.py tests/test_week9_gui_and_acceptance.py docs/Hafta9_Etkilesimli_GUI_Kabul_ve_Stres_Testi_Raporu.md docs/Trello_Hafta9_Kartlari_AhmedTahaOzpinar.md README.md
git commit -m "[AI] #21 Giydirilmis PC GUI v2, uctan uca Tk cizim olcumu, 8-senaryolu stres ve F01-Q02 kabul eklendi"
git push origin main
Write-Output "Hafta 9 Kart 2 Kanit Linki: https://github.com/0zpinar/BitirmeTezi/commit/$(git rev-parse HEAD)"
```
