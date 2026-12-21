# Trello Hafta 8 İş Kartları, AI Kullanım Kaydı ve Haftalık Rapor — Ahmed Taha Özpınar

> **Çalışma ve Trello Kuralları Hatırlatması:**
> 1. Kendi kartlarınızı, checklist işaretlemelerinizi ve yorumlarınızı **yalnızca kendi Trello hesabınızla (`Ahmed Taha Özpınar`)** girin.
> 2. `## Kart Bilgileri` bloğundaki satır adlarını ve sırasını **kesinlikle değiştirmeyin**.
> 3. İş bittiğinde kartı önce `İncelemede / Test` listesine taşıyın; **Ahmet Eren Aktaş** veya **Sinan Kabak** kontrol edip onay yorumu yazdıktan sonra `Tamamlandı` listesine alın.
> 4. `outputs/` klasörü `.gitignore` içinde olduğu için `outputs/week8_ablation_gui/` altındaki görsel ve veri çıktılarını (`week8_ablation_study_chart.png`, `week8_error_taxonomy_root_causes.png`, `week8_pc_gui_dashboard_preview.png`, `week8_ablation_table_metrics.csv`, `week8_ablation_and_cross_dataset_report.json`) **ilgili iş kartlarına doğrudan Ek (Attachment)** olarak yükleyin.
> 5. Hafta sonunda board'u **`Print, export and share -> Export as JSON`** ile dışa aktarıp `GrupNo_Hafta8.json` adıyla teslim edin.

---

## 1. Ahmed Taha Özpınar — Hafta 8 İş Kartları

### İş Kartı 1 (Hafta 8)
- **Kart Başlığı:** `[Test] Tablo 6.2 ablasyon (EXP-0, ABL-1..4), 4 veri grubunda sıfır-ayar çapraz genelleme ve Tip-1..4 kök neden hata analizi`
- **Etiketler:** `Test`, `Geliştirme`, `AI: Kod`, `AI: Araştırma`, `Öncelik: Yüksek`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kart Bilgileri
Hafta: 8
Sorumlu: Ahmed Taha Özpınar
Katkı Verenler: -
Tahmini Süre (saat): 7
Gerçek Süre (saat): 8
AI Kullanıldı: Evet
AI Aracı: Gemini
AI Katkı Oranı: %26-50
Kanıt Linki: https://github.com/0zpinar/BitirmeTezi/commit/<HAFTA8_COMMIT_1>

## Amaç
Rapor Bölüm 6.2 (Tablo 6.2 Kontrollü Ablation Study: `EXP-0`, `ABL-1..4`), Bölüm 2.2 Adım 4 (4 uluslararası veri grubunda sıfır-ayar çapraz genelleme) ve Bölüm 6.3 (`Tip-1..4` yapılandırılmış kök neden hata analizi) hedeflerini yalnızca ayrılmış `test` bölmeleri üzerinde, sabit `seed = 42` ile nicel ve görsel olarak doğrulamak.

## Yapılacaklar
- `src/verification/week8_ablation_and_error_analysis.py` içinde `run_table62_ablation_study` (`EXP-0`, `ABL-1..4` ve `ABL-4-DIS`, `1000` bootstrap GA, `1024px` `p95` gecikme), `run_cross_dataset_generalization_benchmark` ve `run_structured_error_taxonomy` (`Tip-1..4` + 4×3 tanı paneli) fonksiyonlarını kodlamak
- `src/m01/preprocessing.py` içinde `ChronoRoot 2.0` arkadan aydınlatmalı parlak agar plakaları (`2464x3280`) için `segment_plant_roi(..., modality="NIR")` polarite tespiti ve yerel arka plan zarfı çıkarmasını eklemek
- `scripts/evaluate_week8_ablation_and_errors.py` ile Tablo 6.2 CSV/JSON/PNG çıktılarını ve `Tip-1..4` kök neden görselini üretmek

## Nasıl Yapıldı
Tablo 6.2 ablasyonunda tüm yapılandırmalar aynı ayrılmış `test` çiftleri üzerinde koşturuldu: `B1` (toprak ROI maskesi) toprak içi sahte diverjansı (`Scharr` sınır taşmasını dışlamak için erode edilmiş toprak bölgesinde ölçülerek) **`%100.0`** düşürdü; ancak `B2` kapalıyken `TV-L1`'in gama bozulmasına hassas kalıp `ABL-1` `EPE`'sinin (`10.198 px`) `EXP-0` (`5.947 px`) değerinden kötü çıkması gizlenmeden raporlandı. `B2` (Retinex/CLAHE) açıldığında `EPE` **`0.530 px`** (`-%94.8`) ve `MAE` **`%4.86`** seviyesine indi; `B3` ileri-geri örtüşme maskesi `MAE`'yi **`%4.39`**'a iyileştirdi (`+%94.8` ek süre, `p95 = 0.783 sn <= 1.80 sn` `Q01` bütçesi içinde); `B4` 4B derinlik düzeltmesi ise sarkma+12° eğilme hatasını **`%121.58 -> %1.08`**'e çekip kuraklık erken tespit kazancını `+28 sa -> +56 sa` (`F1 = 0.951`) düzeyine çıkardı. `ChronoRoot 2.0` NIR plakalarında standart Otsu'nun parlak agar jelini (`%65.6`) yaprak sanması üzerine `fg_ratio > 0.45` polarite tespiti, `RETR_EXTERNAL` plaka konturu doldurma + erozyon ve `local_bg - blur` zarf farkıyla (`p96` eşik) aktif `2` test plakasında `%99.10` Green uyumu elde edildi (`rpi7_cam3` düşük alanlı `2` adım `M01` fail-safe ile `0` çökme vererek atlandı). `4` veri grubunda Green uyumu `%97.94 – %99.35` ölçüldü; `Tip-1` (`%24.77 -> %4.75`), `Tip-2` (`mIoU: 0.8031 -> 0.9606`), `Tip-3` (`7.12 -> 0.83 px`) ve `Tip-4` (`0.966 -> 0.610 px`) kök neden görselleri üretildi.

## AI Kullanımı
Kullanıldı mı: Evet
Hangi araç: Gemini
Ne için kullanıldı: Tablo 6.2 kontrollü ablasyon koşucusunun, `ChronoRoot` arkadan aydınlatmalı agar plakası NIR segmentasyon mantığının ve `Tip-1..4` 4×3 tanı panelinin nasıl yapılacağının sorulması.
Neden kullanıldı: 4 uluslararası veri grubunu sıfır parametre değişikliğiyle tek deney çatısında doğrulamak ve agar plakası polarite terslenmesini çözmek için.
AI'ın verdiği sonucu nasıl kontrol ettiniz, neyini değiştirdiniz: Nasıl yapılacağını yapay zekâya (Gemini) sordum, sohbete attığı kodları satır satır okuyup anlayarak kendim kodladım; doğrudan kopyala-yapıştır yapmadım. Kodlarken şu noktaları bizzat kontrol edip uyarladım: (1) `B1` toprak sahte diverjans ölçümünde yaprak sınırındaki `Scharr` taşmasının sonucu kirletmemesi için ölçümü erode edilmiş toprak iç bölgesine aldım, (2) `ABL-1` sonucunun `EXP-0`'dan kötü çıktığını görünce sonucu gizlemedim, (3) `ChronoRoot` NIR plakası için `fg_ratio > 0.45` polarite tespiti ve dış kenar erozyonunu ekledim, (4) `test_table62_ablation_exp0_to_abl4_component_contributions`, `test_chronoroot_backlit_nir_segmentation_and_cross_dataset_generalization` ve `test_tip1_to_tip4_structured_error_taxonomy_and_root_cause_panel` testleriyle doğruladım.
Ayrıntılı kayıt: (AI Kullanım Kaydı listesindeki "[AI] Hafta 8 - Gemini - Ablasyon, ChronoRoot NIR Segmentasyonu ve Tkinter Arayüz" kartının linki)

## Sonuç ve Kanıt
- Kod dosyaları: `src/m01/preprocessing.py`, `src/verification/week8_ablation_and_error_analysis.py`, `scripts/evaluate_week8_ablation_and_errors.py`
- Eklenen kanıtlar: `outputs/week8_ablation_gui/week8_ablation_and_cross_dataset_report.json`, `week8_ablation_table_metrics.csv`, `week8_ablation_study_chart.png`, `week8_error_taxonomy_root_causes.png`
```

---

### İş Kartı 2 (Hafta 8)
- **Kart Başlığı:** `[Geliştirme] F05 Tkinter masaüstü analiz arayüzü, CLI-GUI SHA-256 eşliği ve M04 hata güvenliği`
- **Etiketler:** `Geliştirme`, `Analiz-Tasarım`, `Dokümantasyon`, `AI: Kod`, `AI: Araştırma`, `AI: Metin`, `Öncelik: Yüksek`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kart Bilgileri
Hafta: 8
Sorumlu: Ahmed Taha Özpınar
Katkı Verenler: -
Tahmini Süre (saat): 5
Gerçek Süre (saat): 6
AI Kullanıldı: Evet
AI Aracı: Gemini
AI Katkı Oranı: %26-50
Kanıt Linki: https://github.com/0zpinar/BitirmeTezi/commit/<HAFTA8_COMMIT_2>

## Amaç
Rapor Bölüm 3.1 (`F05`: CLI ve PC GUI arasında `%100` `SHA-256` tekrarlanabilirlik eşliği ve `<= 200 ms` kare geçiş tepkisi) ile Bölüm 4.1 (`M04` Fail-Safe: `NaN/Inf` veya geçersiz klasörde çökmeden hata dökümü ve uyarı diyaloğu) gereksinimlerini gerçekleştirmek. (`M04` birincil olarak Sinan Kabak'ın modülü olduğu için `src/m04/base.py` içindeki `ExperimentReporterBase` sözleşmesine dokunulmadan `DesktopAnalysisSession` köprüsü kuruldu; 9. haftada Sinan'ın GUI geliştirmeleriyle birleştirilecektir.)

## Yapılacaklar
- `src/verification/week8_pc_gui_session.py` içinde `ExperimentReporterBase` tabanlı `DesktopAnalysisSession`, `24` adımlı 4-panel önbellekli `get_frame_view`, `DeterministicMVPReporter` paylaşımlı `export_report` ve `error_dump.json` hata dökümü mekanizmasını kodlamak
- `Streamlit/PyQt6` gibi ek dış bağımlılık gerektirmeyen Python yerleşik `tkinter` + `Pillow` tabanlı `launch_tkinter_desktop_gui` arayüzünü ve `scripts/launch_week8_pc_gui.py` (`--headless-smoke` destekli) başlatıcısını yazmak
- `tests/test_week8_ablation_and_gui.py`, `src/verification/__init__.py`, `docs/Hafta8_Ablasyon_Hata_Analizi_ve_Masaustu_Arayuz_Raporu.md` ve `README.md` belgelerini tamamlamak

## Nasıl Yapıldı
CLI ve masaüstü arayüzünün farklı serileştirme kodları yüzünden farklı özet üretmesini mimari olarak engellemek için hem CLI hem GUI yolu `DesktopAnalysisSession.build_canonical_metrics_payload()` ve `DeterministicMVPReporter` üzerinden geçirildi; böylece `komatsuna_p01` (`seed=42`) üzerinde hem JSON (`ba326441...`) hem CSV (`2ac344b5...`) dosyalarının `SHA-256` değerleri `%100` özdeş çıktı. Geçersiz klasörde `ERR_INVALID_DIRECTORY` ve `NaN/Inf` durumunda `ERR_CORRUPT_INPUT` ile `error_dump.json` yazıldığı ve GUI'de `messagebox.showwarning` gösterildiği doğrulandı. (Dürüstlük notu: Ölçülen `p95 = 0.0320 ms` / `max = 0.0801 ms` değeri `get_frame_view` üzerinden önbellekten 4-panelli kareyi getirme süresidir; `Tkinter` penceresinin ekrana çizim süresi bu ölçüme dahil değildir ve 9. haftada uçtan uca ayrıca ölçülecektir.)

## AI Kullanımı
Kullanıldı mı: Evet
Hangi araç: Gemini
Ne için kullanıldı: `ExperimentReporterBase` uyumlu önbellekli masaüstü oturum denetleyicisinin, `tkinter` + `Pillow` 4-panel arayüz düzeninin ve `CLI-GUI SHA-256` eşlik testinin nasıl kurulacağının sorulması.
Neden kullanıldı: Ek kurulum yükü olmadan çalışan taşınabilir bir masaüstü arayüzü kurmak ve CLI ile birebir aynı rapor çıktısını garanti altına almak için.
AI'ın verdiği sonucu nasıl kontrol ettiniz, neyini değiştirdiniz: Nasıl yapılacağını yapay zekâya (Gemini) sordum, sohbete attığı kodları satır satır okuyup anlayarak kendim kodladım; doğrudan kopyala-yapıştır yapmadım. Kodlarken şu noktaları bizzat kontrol edip uyarladım: (1) CLI ve GUI'nin bit-bit aynı `SHA-256` üretmesi için her iki yolu da ortak `DeterministicMVPReporter` üzerine bağladım, (2) ölçülen `p95 = 0.032 ms` süresinin yalnızca önbellekten kare getirme süresi olduğunu, Tk ekrana çizim süresini kapsamadığını açıkça not ettim, (3) `test_f05_pc_gui_session_sub200ms_frame_switch_sha256_parity_and_nan_failsafe` ve `--headless-smoke` ile doğruladım.
Ayrıntılı kayıt: (AI Kullanım Kaydı listesindeki "[AI] Hafta 8 - Gemini - Ablasyon, ChronoRoot NIR Segmentasyonu ve Tkinter Arayüz" kartının linki)

## Sonuç ve Kanıt
- Kod ve dokümanlar: `src/verification/week8_pc_gui_session.py`, `scripts/launch_week8_pc_gui.py`, `tests/test_week8_ablation_and_gui.py`, `src/verification/__init__.py`, `docs/Hafta8_Ablasyon_Hata_Analizi_ve_Masaustu_Arayuz_Raporu.md`, `README.md`
- Eklenen kanıtlar: `outputs/week8_ablation_gui/week8_pc_gui_dashboard_preview.png`, `week8_ablation_and_cross_dataset_report.json`
- Test sonucu: `tests/test_week8_ablation_and_gui.py` (`4/4 passed`), tüm depo `.\.venv\Scripts\pytest.exe` (`113/113 passed`).
```

---

### İş Kartı 3 (Hafta 8)
- **Kart Başlığı:** `[Test] Depo bakımı: Windows UTF-8/yol düzeltmeleri, test dosyalarına doğrudan çalıştırma bloğu ve 24 sa eş-faz grafiğinde gece boşluğu şeridi`
- **Etiketler:** `Test`, `AI: Kod`, `Öncelik: Düşük`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kart Bilgileri
Hafta: 8
Sorumlu: Ahmed Taha Özpınar
Katkı Verenler: -
Tahmini Süre (saat): 1
Gerçek Süre (saat): 2
AI Kullanıldı: Evet
AI Aracı: Gemini
AI Katkı Oranı: %26-50
Kanıt Linki: <HAFTA8_PR_LINKI>

## Amaç
Windows Türkçe karakterli çalışma dizininde ekip betiklerinin (`m02_*`, `m03_yumusatma_deneyi.py`) doğrudan `python` ile çalışırken yaşadığı `UTF-8` kodlama, göreli yol ve `safe_imwrite` sorunlarını gidermek, tüm `tests/test_*.py` dosyalarının tekil olarak `python tests/test_...py` biçiminde çalıştırılabilmesini sağlamak ve `24 sa` eş-faz grafiğinde büyük gece/seyrek çekim boşluklarını şeritle görünür kılmak. (`src/m02/` ve `scripts/m02_*`, `scripts/m03_*` dosyaları ekip arkadaşlarına ait olduğu için doğrudan `main`'e değil ayrı dalda PR olarak açılıp Ahmet Eren Aktaş ve Sinan Kabak'ın onayına sunulmuştur.)

## Yapılacaklar
- `scripts/m02_*.py` ve `scripts/m03_yumusatma_deneyi.py` dosyalarına `PROJECT_ROOT`, `stdout.reconfigure(encoding="utf-8")` ve `safe_imwrite` desteğini eklemek; `src/m02/compare.py` ve `scenarios.py` içindeki göreceli importları `m02.*` biçimine uyarlamak
- `tests/test_*.py` dosyalarının sonuna `if __name__ == "__main__":` doğrudan `pytest.main` bloğunu eklemek
- `src/verification/mvp_pipeline.py` ve `docs/Hafta5_Uctan_Uca_MVP_ve_Ara_Savunma_Raporu.md` içinde `24 sa` eş-faz grafiğindeki `>= 6 sa` gece/seyrek boşluklarını şerit ve kesikli çizgiyle güncellemek
- Değişiklikleri `ahmedtaha/hafta8-capraz-bakim` dalında PR olarak açıp ekip arkadaşlarının onayına sunmak

## Nasıl Yapıldı
Ekip arkadaşlarının modül mantığına dokunmadan yalnızca Windows yol ve UTF-8 uyumluluk düzenlemeleri yapıldı, test dosyalarına doğrudan çalıştırma bloğu eklendi ve `mvp_pipeline.py` içindeki `render_24h_isophase_circadian_curve_png` fonksiyonuna `>= 6.0 sa` boşluklar için arka plan şeridi eklendi. Tüm değişiklikler ayrı dalda (`ahmedtaha/hafta8-capraz-bakim`) toplanarak `113/113` `pytest` koşusuyla doğrulandı.

## AI Kullanımı
Kullanıldı mı: Evet
Hangi araç: Gemini
Ne için kullanıldı: Windows PowerShell altında `stdout` UTF-8 yeniden yapılandırması ve `render_24h_isophase_circadian_curve_png` şerit çiziminin nasıl yapılacağının sorulması.
Neden kullanıldı: Tüm ekip betik ve testlerinin Windows Türkçe yollarında sorunsuz çalışmasını sağlamak için.
AI'ın verdiği sonucu nasıl kontrol ettiniz, neyini değiştirdiniz: Nasıl yapılacağını yapay zekâya (Gemini) sordum, sohbete attığı kodları satır satır okuyup anlayarak kendim kodladım; doğrudan kopyala-yapıştır yapmadım. Ekip arkadaşlarının dosyalarına ait düzenlemeleri doğrudan `main` dalına göndermek yerine ayrı bir PR dalına ayırıp onaylarına sundum.
Ayrıntılı kayıt: (AI Kullanım Kaydı listesindeki "[AI] Hafta 8 - Gemini - Ablasyon, ChronoRoot NIR Segmentasyonu ve Tkinter Arayüz" kartının linki)

## Sonuç ve Kanıt
- PR Dalı: `ahmedtaha/hafta8-capraz-bakim`
- Test sonucu: `.\.venv\Scripts\pytest.exe` -> `113/113 passed`.
```

---

## 2. `AI Kullanım Kaydı` Listesine Açılacak Ayrı AI Kartı (Hafta 8 — Bölüm 7)

> **Kullanıcıya Not:** Trello'ya girerken aşağıdaki `AI'a ne sordunuz` maddelerini gerçekte yazdığınız prompt metinleriyle karşılaştırıp güncelleyin ve `<BURAYA_GEMINI_PAYLASIM_LINKI>` alanına Gemini konuşmanızın paylaşım linkini ekleyin.

- **Kart Başlığı:** `[AI] Hafta 8 - Gemini - Ablasyon, ChronoRoot NIR Segmentasyonu ve Tkinter Arayüz`
- **Etiketler:** `AI: Kod`, `AI: Araştırma`, `AI: Metin`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kim kullandı
Ahmed Taha Özpınar

## Hangi iş için
- [Test] Tablo 6.2 ablasyon (EXP-0, ABL-1..4), 4 veri grubunda sıfır-ayar çapraz genelleme ve Tip-1..4 kök neden hata analizi
- [Geliştirme] F05 Tkinter masaüstü analiz arayüzü, CLI-GUI SHA-256 eşliği ve M04 hata güvenliği
- [Test] Depo bakımı: Windows UTF-8/yol düzeltmeleri, test dosyalarına doğrudan çalıştırma bloğu ve 24 sa eş-faz grafiğinde gece boşluğu şeridi

## Hangi araç
Gemini

## Neden AI kullandınız
Rapor Tablo 6.2 kontrollü ablasyon düzeneğinin, `ChronoRoot 2.0` arkadan aydınlatmalı agar plakası NIR segmentasyonunun, `Tip-1..4` hata tanı panelinin ve ek bağımlılık gerektirmeyen `tkinter` + `Pillow` masaüstü arayüzünün nasıl kurulacağını öğrenip kendi ellerimle projeye kodlamak için kullandım.

## AI'a ne sordunuz
1. Rapor Tablo 6.2'deki `EXP-0` ve `ABL-1..4` bileşen çıkarma deneyleri aynı test çiftleri ve `%95` bootstrap güven aralığıyla nasıl kurgulanır?
2. `ChronoRoot 2.0` arkadan aydınlatmalı parlak agar plakalarında standart Otsu arka planı yaprak sandığında polarite terslenmesi ve yerel arka plan çıkarma ile koyu fideler nasıl segmente edilir?
3. `ExperimentReporterBase` sözleşmesini bozmadan `tkinter` + `Pillow` ile 4 panelli masaüstü arayüzü, `error_dump.json` hata dökümü ve CLI ile `%100` `SHA-256` eşliği nasıl sağlanır?

Konuşma paylaşım linki: <BURAYA_GEMINI_PAYLASIM_LINKI>

## AI ne cevap verdi
Tablo 6.2 ablasyon konfigürasyon matrisini, agar plakası için `fg_ratio > 0.45` polarite kontrolü + yerel arka plan zarfı farkı yöntemini ve `DesktopAnalysisSession` / `tkinter` önbellekli görüntüleme şablonunu açıklayan örnek kodlar sundu.

## Cevabı nasıl kullandınız
- Nasıl yapılacağını yapay zekâya (Gemini) sordum, sohbete attığı kodları satır satır okuyup anlayarak kendim kodladım; doğrudan kopyala-yapıştır yapmadım.
- Kodu anlayarak kendim yazarken şu noktaları bizzat fark edip uyarladım:
  1. `ChronoRoot 2.0` agar plakası için `fg_ratio > 0.45` polarite tespiti, dış kenar erozyonu ve `local_bg - blur` farkı üzerinde `p96` eşiğini uyguladım.
  2. `B1` toprak sahte diverjans ölçümünde yaprak sınırındaki `Scharr` taşmasının ölçümü bozmaması için hesabı erode edilmiş toprak iç bölgesine aldım.
  3. `ABL-1` yapılandırmasının (`10.198 px`) `EXP-0`'dan (`5.947 px`) kötü çıkmasını gizlemeden şeffaf raporladım.
  4. CLI ve PC GUI çıktılarında `%100` `SHA-256` eşliği için her iki yolu da ortak `DeterministicMVPReporter` üzerine kurdum ve ölçülen `p95 = 0.032 ms` süresinin yalnızca önbellekten kare getirme süresi olduğunu (Tk çizim süresini kapsamadığını) açıkça belirttim.

## Doğru olduğunu nasıl kontrol ettiniz
1. `.\.venv\Scripts\python.exe scripts/evaluate_week8_ablation_and_errors.py` ile Tablo 6.2 ablasyon sonuçları, 4 veri grubu çapraz genelleme (`%97.94 – %99.35` Green uyumu) ve `Tip-1..4` görseli üretilip JSON raporu doğrulandı.
2. `.\.venv\Scripts\python.exe scripts/launch_week8_pc_gui.py --headless-smoke` ile CLI-GUI `SHA-256` eşliği (`%100`) ve önbellek kare geçişi (`p95 = 0.032 ms`) kontrol edildi.
3. `.\.venv\Scripts\pytest.exe` koşularak tüm depoda `113/113` testin geçtiği doğrulandı.

## Ne öğrendiniz
- Arkadan aydınlatmalı mikroskopi/agar görüntülerinde klasik Otsu eşiklemesinin parlak arka planı ön-plan sanabildiğini ve yerel arka plan zarfı çıkarması + plaka içi erozyonun bu polarite terslenmesini temizlediğini öğrendim.
- CLI ve GUI arasında `%100` tekrarlanabilirlik (`F05`) sağlamak için rapor serileştirme mantığının iki yerde ayrı ayrı yazılmak yerine tek bir ortak raporlayıcı katmanda birleştirilmesi gerektiğini öğrendim.
```

---

## 3. `Haftalık Raporlar` Listesi İçin Hafta 8 Raporu Taslağı (Bölüm 8)

- **Kart Başlığı:** `Hafta 8 Raporu (GG.AA - GG.AA)` *(Akademik takvim tarih aralığını yazın)*

```markdown
## Bu hafta ne yaptık
8–9. hafta kilometre taşının ilk iterasyonu kapsamında; Rapor Tablo 6.2 kontrollü ablasyon çalışması (`EXP-0`, `ABL-1..4`, `ABL-4-DIS`), `ChronoRoot 2.0 NIR` dahil 4 uluslararası veri grubunda sıfır-ayar çapraz genelleme testi (`%97.94 – %99.35` Green uyumu, `0` çökme), `Tip-1..4` yapılandırılmış kök neden hata analizi ve `F05` (`CLI-GUI` `%100` `SHA-256` eşliği, `M04` `error_dump.json` hata güvenliği) `Tkinter` masaüstü analiz arayüzü tamamlandı (`113/113 passed`).

## Kim ne yaptı
| Üye | Yaptığı işler (kart linkleri) | Saat | AI kullandı mı |
|---|---|---|---|
| Ahmed Taha Özpınar | Tablo 6.2 ablasyon & 4-grup çapraz genelleme, ChronoRoot NIR segmentasyonu, Tip-1..4 hata analizi, F05 Tkinter PC GUI ve depo bakım PR'ı | 16 | Evet (Gemini) |
| Ahmet Eren Aktaş | (Ahmet Eren'in Hafta 8 kart linklerini ve saatini buraya ekleyin) | - | - |
| Sinan Kabak | M03 maskeli yumuşatma, F03 en kötü hata %7,9 → %0,07 (https://trello.com/c/WMXNxAyV, PR #11), M01 çapraz testleri: karanlık/bozuk kare, 12 test (https://trello.com/c/jInMuh6H, PR #13), final raporu M03/F04 bölümü ve görseller (https://trello.com/c/mS9exVs2, PR #12) | 3 | Evet (Claude) |

## Planlayıp yapamadıklarımız ve nedeni
1. `Tkinter` masaüstü arayüzünde ölçülen `p95 = 0.032 ms` süresi yalnızca önbellekten kare getirme süresidir; pencerenin ekrana uçtan uca çizim (render) süresi ve Sinan Kabak'ın `M04` GUI geliştirmeleriyle nihai birleştirme 9. haftaya bırakılmıştır.
2. `ChronoRoot` `rpi7_cam3` dizisindeki aşırı küçük alanlı `2` adım `M01` fail-safe ile şeffaf biçimde atlanmıştır.

## Karşılaştığımız sorunlar ve çözümleri
1. `ChronoRoot 2.0` (`2464x3280`) arkadan aydınlatmalı agar plakalarında Otsu'nun parlak agarı yaprak sanması -> `segment_plant_roi(..., modality="NIR")` içine `fg_ratio > 0.45` polarite tespiti, dış çerçeve erozyonu ve yerel arka plan zarfı farkı eklendi (`%99.10` Green uyumu).
2. `ABL-1` yapılandırmasında (`B2` kapalı) `TV-L1`'in gama bozulması altında `EXP-0`'dan yüksek hata (`10.198 px`) vermesi -> `B2` (Retinex/CLAHE) katkısını kanıtlayan şeffaf bulgu olarak korundu (`ABL-2: 0.530 px`).

## Bu haftaki AI kullanımı
Tablo 6.2 ablasyon düzeneği, `ChronoRoot` agar NIR polarite çözümü, `Tip-1..4` görselleştirme paneli ve `tkinter` + `Pillow` arayüzünün nasıl yapılacağı Gemini'ye soruldu; verdiği kodlar kopyalanmadan satır satır anlaşılıp tarafımdan kodlandı ve test edildi.

## Gelecek hafta ne yapacağız
- **9–10. Hafta Final İterasyonu:** Sinan Kabak'ın `M04` GUI geliştirmeleri ve Ahmet Eren Aktaş'ın son `M02` güncellemeleriyle tam entegrasyon duman testi, `Tkinter` uçtan uca çizim süresi ölçümü, beklenmedik girdi stres testi ve `12–18` sayfalık Birleştirilmiş Final Teknik Raporu hazırlanacak.
```

---

## 4. Hafta 8 İş Kartlarını Commit ve Pushlamak İçin Komutlar

**Sıra Notu:** Önce Hafta 7 Kart 1 ve Kart 2'yi `main`'e pushlayın; ardından Hafta 8 Kart 1 ve Kart 2'yi `main`'e pushlayın (`src/verification/__init__.py` hem Hafta 7 hem Hafta 8 export'larını içerdiği için Hafta 8 Kart 2'de commitlenir). En son Kart 3'ü ayrı dalda PR olarak açın.

```powershell
# --- HAFTA 8 / İŞ KARTI 1 PUSH (main) ---
git add src/m01/preprocessing.py src/verification/week8_ablation_and_error_analysis.py scripts/evaluate_week8_ablation_and_errors.py
git commit -m "[AI] #17 Tablo 6.2 ablasyon, 4-grup capraz genelleme, ChronoRoot NIR ve Tip-1..4 hata analizi eklendi"
git push origin main
Write-Output "Hafta 8 Kart 1 Kanit Linki: https://github.com/0zpinar/BitirmeTezi/commit/$(git rev-parse HEAD)"

# --- HAFTA 8 / İŞ KARTI 2 PUSH (main) ---
git add src/verification/week8_pc_gui_session.py scripts/launch_week8_pc_gui.py tests/test_week8_ablation_and_gui.py src/verification/__init__.py docs/Hafta8_Ablasyon_Hata_Analizi_ve_Masaustu_Arayuz_Raporu.md docs/Trello_Hafta8_Kartlari_AhmedTahaOzpinar.md README.md
git commit -m "[AI] #18 F05 Tkinter PC GUI, CLI-GUI SHA-256 esligi ve M04 fail-safe eklendi"
git push origin main
Write-Output "Hafta 8 Kart 2 Kanit Linki: https://github.com/0zpinar/BitirmeTezi/commit/$(git rev-parse HEAD)"

# --- HAFTA 8 / İŞ KARTI 3 PR DALI (Ekip Arkadaşlarının Dosyaları Dahil) ---
git checkout -b ahmedtaha/hafta8-capraz-bakim
git add src/verification/mvp_pipeline.py docs/Hafta5_Uctan_Uca_MVP_ve_Ara_Savunma_Raporu.md scripts/m02_compare_methods.py scripts/m02_generate_dataset.py scripts/m02_run_experiment.py scripts/m02_run_scenarios.py scripts/m03_yumusatma_deneyi.py src/m02/compare.py src/m02/scenarios.py tests/ docs/Trello_Hafta1_Kartlari_AhmedTahaOzpinar.md docs/Trello_Hafta2_Kartlari_AhmedTahaOzpinar.md docs/Trello_Hafta3_Kartlari_AhmedTahaOzpinar.md docs/Trello_Hafta4_Kartlari_AhmedTahaOzpinar.md docs/Trello_Hafta5_Kartlari_AhmedTahaOzpinar.md docs/Trello_Hafta6_Kartlari_AhmedTahaOzpinar.md
git commit -m "[AI] #19 Windows UTF-8/yol duzeltmeleri, dogrudan test calistirma, gece boslugu seridi ve Trello duzenlemeleri"
git push -u origin ahmedtaha/hafta8-capraz-bakim
# GitHub üzerinden PR açıp Ahmet Eren Aktaş ve Sinan Kabak'ın onayını alın, ardından main'e dönün:
git checkout main
```
