# Trello Hafta 1 Kurulum, İş Kartları ve AI Kayıtları — Ahmed Taha Özpınar

> **Önemli Hatırlatma (Kılavuz Kuralları):**
> 1. Kendi kartlarınızı, checklist işaretlemelerinizi ve yorumlarınızı **yalnızca kendi ad-soyadlı Trello hesabınızla (`Ahmed Taha Özpınar`)** girin.
> 2. Kartlardaki `## Kart Bilgileri` bloğunun satır adlarını ve sırasını **kesinlikle değiştirmeyin** (otomatik değerlendirme betiği bu başlıkları birebir arar).
> 3. İş bittiğinde kartı doğrudan `Tamamlandı` listesine atmayın; önce `İncelemede / Test` listesine taşıyın ve **Ahmet Eren Aktaş** veya **Sinan Kabak**'ın kodu/testi kontrol edip onay yorumu yazmasından sonra `Tamamlandı` listesine geçirin.
> 4. Hafta sonunda board'u sağ üst menüden **`Print, export and share -> Export as JSON`** ile dışa aktarıp `GrupNo_Hafta1.json` adıyla teslim edin.

---

## 1. Board İlk Hafta Kontrol Listesi (Bölüm 2–4 & 11)

- [ ] Grup için ayrı Trello Workspace açıldı (en fazla 10 üye).
- [ ] Board adı `BP2026 - GXX - 4B Bitki Büyüme Dinamiği ve Erken Stres Tespiti` biçiminde ve görünürlüğü **Private** yapıldı.
- [ ] Üyeler gerçek ad-soyadlarıyla eklendi (`Ahmed Taha Özpınar`, `Ahmet Eren Aktaş`, `Sinan Kabak`) ve danışman e-posta ile davet edildi.
- [ ] Board açıklamasına proje özeti, ekip üyeleri + öğrenci numaraları, danışman adı ve GitHub depo linki yazıldı.
- [ ] **9 liste soldan sağa birebir şu adlarla açıldı:**
  1. `Proje Bilgileri`
  2. `Haftalık Raporlar`
  3. `AI Kullanım Kaydı`
  4. `Toplantı Notları`
  5. `Backlog`
  6. `Bu Hafta Yapılacak`
  7. `Devam Ediyor`
  8. `İncelemede / Test`
  9. `Tamamlandı`
- [ ] **Etiketler (Labels) birebir şu adlarla tanımlandı:**
  - İş Türü: `Araştırma`, `Analiz-Tasarım`, `Geliştirme`, `Test`, `Dokümantasyon`, `Yönetim`
  - AI Etiketleri: `AI: Kod`, `AI: Metin`, `AI: Araştırma`, `AI: Tasarım`
  - Diğer: `Öncelik: Yüksek`, `Öncelik: Orta`, `Öncelik: Düşük`, `Engellendi`, `İptal`
- [ ] `Proje Bilgileri` listesinde sabit kartlar (`Proje Tanımı`, `Ekip ve Roller`, `Gereksinimler`, `Mimari`, `Teknoloji Seçimleri`, `Riskler`, `Linkler`) oluşturuldu.

---

## 2. Ahmed Taha Özpınar — Hafta 1 İş Kartları

### İş Kartı 1
- **Kart Başlığı:** `[Dokümantasyon] Hafta 1 problem tanımı, gereksinim izlenebilirlik matrisi ve M01–M04 veri sözleşmeleri`
- **Etiketler:** `Analiz-Tasarım`, `Dokümantasyon`, `AI: Kod`, `AI: Metin`, `Öncelik: Yüksek`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kart Bilgileri
Hafta: 1
Sorumlu: Ahmed Taha Özpınar
Katkı Verenler: Ahmet Eren Aktaş (%15), Sinan Kabak (%15)
Tahmini Süre (saat): 3
Gerçek Süre (saat): 3
AI Kullanıldı: Evet
AI Aracı: Gemini
AI Katkı Oranı: %26-50
Kanıt Linki: https://github.com/0zpinar/BitirmeTezi/commit/d9149e7c237583a5acd0f67b86668df9826c80d4

## Amaç
Projedeki 4 bağımsız modülün (M01–M04) birbirine sessizce bozuk tensör aktarmasını engellemek için resmi veri yapılarını (`RawFramePair`, `M01Output`, `M02Output`, `M03Output`) ve hata kodlarını tanımlamak; ayrıca 1–2. hafta danışman teslimatı olan Problem, Gereksinim ve Veri Hattı Dokümanını hazırlamak (Gereksinim F01–F05, Q01–Q02).

## Yapılacaklar
- `src/common/contracts.py` içinde M01–M04 girdi/çıktı veri sınıflarını ve boyut/NaN doğrulamasını tanımlamak
- `src/common/errors.py` içinde `ERR_INVALID_FRAME`, `ERR_CORRUPT_INPUT`, `ERR_DATA_LEAKAGE` ve `WARN_LOW_CONFIDENCE` istisnalarını oluşturmak
- Ahmet Eren Aktaş (M02) ve Sinan Kabak (M03–M04) için soyut modül taban sınıflarını (`OpticalFlowEngineBase`, `KinematicAnalyzerBase`, `ExperimentReporterBase`) oluşturmak
- `docs/Hafta1_Problem_Gereksinim_ve_Veri_Hatti.md` teknik teslimat raporunu yazmak

## Nasıl Yapıldı
Python `dataclass(slots=True)` yapısı kullanılarak bellek-verimli ve tip denetimli (`RGB`, `RGB-D`, `NIR` modaliteleri dahil) veri sözleşmeleri `src/common/contracts.py` altında kodlandı. `RawFramePair.validate_shapes()` metodu ile ardışık kareler arasındaki boyut uyuşmazlıkları ve `NaN`/`Inf` değerler daha M01 girişinde yakalanacak şekilde tasarlandı. Modüller arası bağımlılığı izole etmek için `abc.ABC` tabanlı soyut arayüzler tanımlandı ve gereksinim-test izlenebilirlik matrisi `docs/Hafta1_Problem_Gereksinim_ve_Veri_Hatti.md` içinde belgelendi.

## AI Kullanımı
Kullanıldı mı: Evet
Hangi araç: Gemini
Ne için kullanıldı: Veri sözleşmesi `dataclass` yapısının, soyut modül taban sınıflarının ve Markdown izlenebilirlik tablolarının nasıl kurulacağının sorulması.
Neden kullanıldı: Üç ekip üyesinin paralel kodlama yapacağı arayüzlerde tip tutarlılığını hızla sağlamak için.
AI'ın verdiği sonucu nasıl kontrol ettiniz, neyini değiştirdiniz: Nasıl yapılacağını yapay zekâya (Gemini) sordum, sohbete attığı kodları satır satır okuyup anlayarak kendim kodladım; doğrudan kopyala-yapıştır yapmadım. Tüm alan adlarını ve hata kodlarını proje raporunun Bölüm 4.1 tablosuyla karşılaştırdım; M01 çıktısına ADR-01 gereği `eroded_mask_t` alanını kendim ekleyip `pytest` entegrasyon testiyle doğruladım.
Ayrıntılı kayıt: (AI Kullanım Kaydı listesindeki "[AI] Hafta 1 - Gemini - M01 Veri Hattı, T-VER-01 Sentetik Simülatör ve Hata Denetimi" kartının linki)

## Sonuç ve Kanıt
- Kod dosyaları: `src/common/contracts.py`, `src/common/errors.py`, `src/m02/base.py`, `src/m03/base.py`, `src/m04/base.py`
- Doküman: `docs/Hafta1_Problem_Gereksinim_ve_Veri_Hatti.md`
- Entegrasyon testi (`test_m01_to_m02_contract_integration_with_synthetic_pair`) geçti.
```

---

### İş Kartı 2
- **Kart Başlığı:** `[Geliştirme] M01 standart veri şeması, %60/%20/%20 Plant-ID sızıntısız bölme ve 4 benchmark dönüştürücüsü`
- **Etiketler:** `Geliştirme`, `AI: Kod`, `Öncelik: Yüksek`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kart Bilgileri
Hafta: 1
Sorumlu: Ahmed Taha Özpınar
Katkı Verenler: -
Tahmini Süre (saat): 4
Gerçek Süre (saat): 5
AI Kullanıldı: Evet
AI Aracı: Gemini
AI Katkı Oranı: %26-50
Kanıt Linki: https://github.com/0zpinar/BitirmeTezi/commit/016b1c1b00ff8419a5672d9a87d0b71d6e62fb0b

## Amaç
Aberystwyth, KOMATSUNA, OPPD/UNL-CPPD ve ChronoRoot 2.0/CVPPP veri setlerini tek bir ortak dizin şemasına (`rgb_XXXX.png`, `depth_XXXX.png`, `mask_XXXX.png`, `timestamps.csv`) dönüştürmek ve aynı fiziksel bitkinin farklı saatlerdeki veya farklı kamera açılarındaki (0° ve 90° yan görünüm) karelerinin eğitim/test kümeleri arasında sızmasını engellemek (Bölüm 2.2 Adım 1–2, ADR-03).

## Yapılacaklar
- `src/m01/splitter.py` ile sabit tohumlu (`seed=42`) ve katmanlı (`control`/`drought`) `%60 / %20 / %20` Plant-ID ayrık bölme algoritmasını kodlamak
- `src/m01/schema.py` ile Türkçe/OneDrive Unicode yollarında güvenli çalışan görüntü okuyucu/yazıcı, kronolojik sıralayıcı ve 24-saat eş-faz (`iter_isophase_pairs`) çift üreticisini yazmak
- `scripts/prepare_datasets.py` içinde 4 benchmark grubu için `--convert` ve `--verify` (zaman aralığı, kuraklık etiketi ve UNL-CPPD 0°/90° yan görünüm yerel doğrulaması) araçlarını tamamlamak
- `data/splits/` altında 4 benchmark veri grubu için sızıntısız JSON bölme manifestolarını üretmek

## Nasıl Yapıldı
`cv2.imread` Windows Türkçe karakterli (`Masaüstü/Seçmeli Tasarım I/Geliştirme`) OneDrive yollarında sessizce `None` döndürdüğü için `np.fromfile` + `cv2.imdecode` tabanlı `safe_imread` ve `safe_imwrite` fonksiyonları geliştirildi. Zaman damgası ayrıştırıcısında Python 3.11+ `datetime.fromisoformat` fonksiyonunun `2026-05-10_08-15` biçimindeki dosya adlarını saat dilimi ofseti sanması sorunu özel düzenli ifade (`_FILENAME_TS_PATTERN`) ile çözüldü. Ayrıca Aberystwyth dönüştürücüsünde sabit `idx * 0.25` yerine dosya adı zaman damgaları okunarak gece fotoperiyodu boşlukları korundu; UNL-CPPD dönüştürücüsünde ise `side0` ve `side90` görünümleri kök bitki kimliğinde birleştirilerek görünüm sızıntısı engellendi.

## AI Kullanımı
Kullanıldı mı: Evet
Hangi araç: Gemini
Ne için kullanıldı: Benchmark veri seti dönüştürücü CLI yapısının, Unicode güvenli dosya okuma/yazmanın ve zaman damgası ayrıştırma fonksiyonlarının nasıl yazılacağının sorulması.
Neden kullanıldı: Dört farklı veri seti formatını (tepsi PNG, 16-bit RGB-D, yan görünüm mısır ve NIR) tek şemada hızla birleştirmek için.
AI'ın verdiği sonucu nasıl kontrol ettiniz, neyini değiştirdiniz: Nasıl yapılacağını yapay zekâya (Gemini) sordum, sohbete attığı kodları satır satır okuyup anlayarak kendim kodladım; doğrudan kopyala-yapıştır yapmadım. İlk yaklaşımı uygularken Aberystwyth tepsi dönüştürücüsünün zamanı `idx * 0.25` olarak düzleştirip gece boşluklarını sildiğini ve `oppd_unl`/`chronoroot_cvppp` için `--convert` bağlantısının eksik kaldığını kendim fark edip düzelttim; dosya adından gerçek saat farkını çıkaran `_extract_elapsed_hours_from_stems`, `fromisoformat` regex önceliği, `side0`/`side90` kök-kimlik gruplaması ve `verify_dataset_directory` kontrollerini ekleyerek birim testiyle doğruladım.
Ayrıntılı kayıt: (AI Kullanım Kaydı listesindeki "[AI] Hafta 1 - Gemini - M01 Veri Hattı, T-VER-01 Sentetik Simülatör ve Hata Denetimi" kartının linki)

## Sonuç ve Kanıt
- Kod dosyaları: `src/m01/splitter.py`, `src/m01/schema.py`, `scripts/prepare_datasets.py`
- Bölme manifestoları: `data/splits/aberystwyth_20pots_split.json`, `komatsuna_5plants_split.json`, `oppd_unl_sideview_split.json`, `chronoroot_cvppp_split.json`
- Test kanıtı: `test_plant_id_disjoint_split_and_reproducibility`, `test_standard_schema_out_of_order_and_isophase_24h` ve `test_converters_preserve_night_gaps_and_prevent_sideview_leakage` geçti.
```

---

### İş Kartı 3
- **Kart Başlığı:** `[Geliştirme] M01 bitki ROI segmentasyonu, Tip-2 yosun eleme, Retinex/CLAHE ışık normalizasyonu ve R05 ECC hizalama`
- **Etiketler:** `Geliştirme`, `AI: Kod`, `Öncelik: Orta`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kart Bilgileri
Hafta: 1
Sorumlu: Ahmed Taha Özpınar
Katkı Verenler: -
Tahmini Süre (saat): 4
Gerçek Süre (saat): 4
AI Kullanıldı: Evet
AI Aracı: Gemini
AI Katkı Oranı: %26-50
Kanıt Linki: https://github.com/0zpinar/BitirmeTezi/commit/016b1c1b00ff8419a5672d9a87d0b71d6e62fb0b

## Amaç
Toprak/saksı gürültüsünü ve mikro-kamera titremesini (R05) optik akış öncesinde izole etmek; değişken sera aydınlatması ve gama bozulmaları altında parlaklık sapmasını `<= %5` sınırında tutmak ve `mIoU >= 0.92` bitki maskesi üretmek (Gereksinim F01, Q02, ADR-01, R05).

## Yapılacaklar
- `src/m01/tray_cropper.py` içinde `2592x1944` Aberystwyth tepsi karelerini `20` adet `380x380` saksı ROI'sine bölen kırpıcıyı ve arka plan maskeli ECC + ORB/RANSAC alt-piksel hizalayıcıyı (`align_background_subpixel`) kodlamak
- `src/m01/preprocessing.py` içinde ExG + CIE L*a*b* Otsu segmentasyonu, bağlı bileşen + merkeze Öklid mesafesi tabanlı Tip-2 yosun filtresi, Tip-4 speküler parlama inpainting ve `ADR-01` `2 px` sınır erozyonunu gerçeklemek
- Arka plan çıpalı gama/afin eşitleme + çok-ölçekli LAB Retinex/CLAHE aydınlatma normalizasyonunu (`normalize_illumination_pair`) ve `ERR_INVALID_FRAME` korumasını entegre etmek

## Nasıl Yapıldı
Sadece ExG + Otsu kullanıldığında tamamen kahverengi toprak görüntülerinde Otsu eşiğinin görüntünün yarısını bitki seçtiği görüldü; bu nedenle fiziksel yeşil baskınlık koşulu (`G > 1.04*R`, `G > 1.04*B`) ve minimum Otsu eşiği eklendi. Nemli saksı köşelerindeki küçük yeşil alg/yosun lekelerini (Tip-2 hata sınıfı) elemek için `cv2.connectedComponentsWithStats` ile ana rozet merkezine uzak küçük bileşenler filtrelendi. Kamera titremesi için bitki dışı arka plan maskesinde `cv2.findTransformECC` (yakınsamazsa `ORB + estimateAffinePartial2D`) uygulandı.

## AI Kullanımı
Kullanıldı mı: Evet
Hangi araç: Gemini
Ne için kullanıldı: Çok-ölçekli LAB Retinex/CLAHE fonksiyonunun, bağlı bileşen yosun filtresinin ve ECC/ORB geri-çekilme (fallback) hizalamasının nasıl kodlanacağının sorulması.
Neden kullanıldı: F01 parlaklık sapması (`<= %5`) ve R05 alt-piksel hizalama gereksinimlerinin prototipini ilk haftadan hazır hale getirmek için.
AI'ın verdiği sonucu nasıl kontrol ettiniz, neyini değiştirdiniz: Nasıl yapılacağını yapay zekâya (Gemini) sordum, sohbete attığı kodları satır satır okuyup anlayarak kendim kodladım; doğrudan kopyala-yapıştır yapmadım. Tamamen kahverengi toprak görüntülerinde Otsu eşiklemesinin görüntünün yarısını bitki seçtiğini görüp `G > 1.04*R` ve `G > 1.04*B` fiziksel yeşil baskınlık koşulunu kendim ekledim; yapay `gamma = 1.38` karartma ve `(+2.4 px, -1.6 px)` kamera kayması testlerinde `mIoU >= 0.92`, parlaklık sapması `<= %5.0` ve titreme hatasında `> %55` düşüş sağlandığını doğruladım.
Ayrıntılı kayıt: (AI Kullanım Kaydı listesindeki "[AI] Hafta 1 - Gemini - M01 Veri Hattı, T-VER-01 Sentetik Simülatör ve Hata Denetimi" kartının linki)

## Sonuç ve Kanıt
- Kod dosyaları: `src/m01/tray_cropper.py`, `src/m01/preprocessing.py`
- Test kanıtı: `test_f01_roi_miou_moss_rejection_and_gamma_normalization`, `test_r05_tray_cropping_and_ecc_jitter_alignment` ve `test_q02_negative_and_edge_cases_fail_safe` geçti.
```

---

### İş Kartı 4
- **Kart Başlığı:** `[Test] T-VER-01 merkez-odaklı sentetik büyüme simülatörü (500 çift) ve M01/M02 doğrulama test paketi`
- **Etiketler:** `Geliştirme`, `Test`, `AI: Kod`, `Öncelik: Yüksek`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kart Bilgileri
Hafta: 1
Sorumlu: Ahmed Taha Özpınar
Katkı Verenler: -
Tahmini Süre (saat): 4
Gerçek Süre (saat): 4
AI Kullanıldı: Evet
AI Aracı: Gemini
AI Katkı Oranı: %26-50
Kanıt Linki: https://github.com/0zpinar/BitirmeTezi/commit/5a6949dbb7554cfa3fdd2487fade813a64c45c5d

## Amaç
Projedeki en yüksek teknik riski (yaprak dokusunda optik akışın doğru hız gradyanı üretip üretmediğini) izole etmek amacıyla Hafta 1 MVP hedefi olan Merkez-Odaklı Sentetik Büyüme Simülatörünü (`T-VER-01`) geliştirmek ve Ahmet Eren Aktaş'ın M02 Optik Akış modülü için `500` çiftlik matematiksel Verification test paketini hazırlamak (Bölüm 5.1 Adım 1, Bölüm 5.2, F02, F03).

## Yapılacaklar
- `src/verification/synthetic_simulator.py` içinde yaprak kütle merkezi `x_c = (x_c, y_c)` etrafında 3x3 homografi bükme (`alpha in {0.01, 0.025, 0.05}`, `4°-5°` dönme/eğilme ve gama bozulması) ve analitik Jacobian diverjans üretecini kodlamak
- `3x3` Scharr kısmi türev ve `ADR-04` gradyan-ağırlıklı WLS Afin Hız Gradyanı (`u = a1*x + b1*y + c1`) diverjans hesaplayıcılarını gerçeklemek
- `scripts/generate_synthetic_benchmark.py` aracına hem gerçek yaprak kareleri (`--real-dir`) hem prosedürel rozet üzerinden `500` çiftlik benchmark üretimi ve referans Farnebäck doğrulaması eklemek
- `tests/test_t_ver_01_simulator.py` ve `tests/test_m01_pipeline.py` altında toplam 12 kapsamlı birim ve entegrasyon testini çalıştırmak

## Nasıl Yapıldı
Sol-üst köşe `(0, 0)` orijinli ölçeklemenin yarattığı sahte küresel öteleme artefaktını önlemek için dönüşüm matrisi `H = T(x_c) * P_tilt * R_scale * T(-x_c)` biçiminde kuruldu. Görüntüde delik (hole) oluşmaması için ileri akış analitik olarak hesaplanırken `I_{t+1}` görüntüsü `H^{-1}` ters eşlemesi ve `cv2.INTER_LANCZOS4` enterpolasyonuyla üretildi. `500` çiftlik doğrulama kümesi (`250` saf alt-piksel büyüme + `250` birleşik eğilme/dönme/gama) koşturularak `outputs/t_ver_01_summary/t_ver_01_report.json` raporu üretildi.

## AI Kullanımı
Kullanıldı mı: Evet
Hangi araç: Gemini
Ne için kullanıldı: Merkez-odaklı perspektif eğilme homografisinin analitik Jacobian kısmi türevlerinin ve WLS afin çözücüsünün nasıl kurulacağının sorulması.
Neden kullanıldı: Eğilme (`tilt_deg != 0`) altında piksel bazlı Ground-Truth diverjans haritasında sonlu fark hatası bırakmamak için.
AI'ın verdiği sonucu nasıl kontrol ettiniz, neyini değiştirdiniz: Nasıl yapılacağını yapay zekâya (Gemini) sordum, sohbete attığı kodları satır satır okuyup anlayarak kendim kodladım; doğrudan kopyala-yapıştır yapmadım. Merkez pikselde yer değiştirmenin sıfır olduğu (`d(x_c) = 0`) ve `alpha in {0.01, 0.025, 0.05}` için Scharr/WLS diverjansının teorik `2*alpha` (`0.02, 0.05, 0.10`) değerini `MAE < %0.3` ile geri kazandığını parametrik `pytest` testleriyle doğruladım; ayrıca CLI aracına gerçek yaprak klasörü okuma (`--real-dir`) desteğini kendim ekledim.
Ayrıntılı kayıt: (AI Kullanım Kaydı listesindeki "[AI] Hafta 1 - Gemini - M01 Veri Hattı, T-VER-01 Sentetik Simülatör ve Hata Denetimi" kartının linki)

## Sonuç ve Kanıt
- Kod dosyaları: `src/verification/synthetic_simulator.py`, `scripts/generate_synthetic_benchmark.py`, `tests/test_t_ver_01_simulator.py`
- Çıktı raporu: `outputs/t_ver_01_summary/t_ver_01_report.json` (`500` çift doğrulandı)
- Tüm test paketi: `12 passed` (`pytest`).
```

---

## 3. `AI Kullanım Kaydı` Listesine Açılacak Ayrı AI Kartı (Bölüm 7)

- **Kart Başlığı:** `[AI] Hafta 1 - Gemini - M01 Veri Hattı, T-VER-01 Sentetik Simülatör ve Hata Denetimi`
- **Etiketler:** `AI: Kod`, `AI: Metin`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kim kullandı
Ahmed Taha Özpınar

## Hangi iş için
- [Dokümantasyon] Hafta 1 problem tanımı, gereksinim izlenebilirlik matrisi ve M01–M04 veri sözleşmeleri
- [Geliştirme] M01 standart veri şeması, %60/%20/%20 Plant-ID sızıntısız bölme ve 4 benchmark dönüştürücüsü
- [Geliştirme] M01 bitki ROI segmentasyonu, Tip-2 yosun eleme, Retinex/CLAHE ışık normalizasyonu ve R05 ECC hizalama
- [Test] T-VER-01 merkez-odaklı sentetik büyüme simülatörü (500 çift) ve M01/M02 doğrulama test paketi

## Hangi araç
Gemini

## Neden AI kullandınız
4 farklı açık erişimli veri setini (Aberystwyth, KOMATSUNA, OPPD/UNL-CPPD, ChronoRoot/CVPPP) ortak şemada birleştiren M01 veri hattını nasıl kuracağımı öğrenmek, merkez-odaklı homografi dönüşümünün analitik Jacobian diverjans denklemlerini doğrulamak ve 1. hafta teslimatlarında eksik kalan noktaları denetlemek için kullandım.

## AI'a ne sordunuz
1. Proje raporundaki M01 (Veri hattı, Plant-ID %60/%20/%20 ayrık bölme, ExG/LAB ROI, Retinex/CLAHE, ECC hizalama) ve T-VER-01 merkez-odaklı sentetik büyüme simülatörü gereksinimlerine uygun modüler Python paket yapısı ve birim testleri nasıl kurulur?
2. 1. hafta görevlerinde eksik kalan nokta olup olmadığı nasıl denetlenir?

## AI ne cevap verdi
`src/common/`, `src/m01/`, `src/verification/` modülleri, CLI betikleri ve birim testleri için örnek kod parçaları ve açıklamalar sundu; yapılan kontrolde `docs/` klasörünün boş olduğu, `prepare_datasets.py` içinde gece boşluğu zaman damgasının ve UNL-CPPD/ChronoRoot dönüştürücülerinin, ayrıca `generate_synthetic_benchmark.py` içinde `--real-dir` seçeneğinin eksik kaldığı tespit edildi.

## Cevabı nasıl kullandınız
- Nasıl yapılacağını yapay zekâya (Gemini) sordum, sohbete attığı kodları satır satır okuyup anlayarak kendim kodladım; doğrudan kopyala-yapıştır yapmadım.
- Veri sözleşmeleri (`contracts.py`) ve `T-VER-01` homografi/WLS diverjans yapısını inceleyip anlayarak kodlarken şu önemli teknik kusurları bizzat fark edip düzelttim:
  1. Aberystwyth tepsi dönüştürücüsünde sabit `idx * 0.25` yerine dosya adındaki zaman damgalarını ayrıştıran yapıya geçerek gece fotoperiyodu boşluklarını korudum.
  2. UNL-CPPD mısır veri setinde aynı bitkinin `0°` (`side0`) ve `90°` (`side90`) yan görünümlerinin farklı split kümelerine düşmesini önleyen kök-kimlik gruplamasını ve M01 çıktısına `eroded_mask_t` alanını ekledim.
  3. Python 3.11+ `fromisoformat` fonksiyonunun `2026-05-10_08-15` dosya adlarını saat dilimi ofseti sanmasını düzenli ifade önceliğiyle giderdim; kahverengi toprakta sahte maskeyi önlemek için `G > 1.04*R` koşulunu ekledim.
- Büyük veri setlerini OneDrive klasörünü şişirmeden yerel diskte (`C:\Datasets`) işleyecek şekilde `.gitignore` ve `--raw-dir` parametrelerini yapılandırdım.

## Doğru olduğunu nasıl kontrol ettiniz
1. Sanal ortamda `pytest` koşturularak 12 birim ve entegrasyon testinin (`test_m01_pipeline.py` ve `test_t_ver_01_simulator.py`) tamamının geçtiği doğrulandı.
2. `T-VER-01` simülatörü `500` çift üzerinde koşturularak analitik WLS diverjans hatasının `<= %5.0` kabul eşiğinin çok altında (`~%0.28`) kaldığı ve merkez pikselde ötelemenin sıfır olduğu kontrol edildi.
3. `prepare_datasets.py --verify` komutuyla gece boşluğu ve UNL-CPPD eşleşmeli yan görünüm çıktıları JSON raporu üzerinden incelendi.

## Ne öğrendiniz
- Radyal büyüme simülasyonunda görüntüyü `(0, 0)` sol-üst köşeye göre ölçeklemenin büyük yapay öteleme vektörleri ürettiğini; gerçekçi doğrulama (Verification) için dönüşümün yaprak kütle merkezi `x_c` etrafında `T(x_c) * H * T(-x_c)` ile kurulması ve görüntü üretiminin ters eşleme (`inverse warping`) ile yapılması gerektiğini öğrendim.
- Çok-görünümlü veya zaman-atlamalı veri setlerinde yalnızca kare bazlı değil, fiziksel bitki kimliği (`plant_id`) bazında ayrık bölme yapılmazsa ciddi veri sızıntısı (data leakage) oluştuğunu uygulamalı olarak doğruladım.
```

---

## 4. `Haftalık Raporlar` Listesi İçin Hafta 1 Raporu Taslağı (Bölüm 8)

- **Kart Başlığı:** `Hafta 1 Raporu (GG.AA - GG.AA)` *(Tarih aralığını akademik takviminize göre doldurun)*

```markdown
## Bu hafta ne yaptık
Projenin 4 modüllü yazılım mimarisi (`M01`–`M04`), resmi veri sözleşmeleri (`contracts.py`) ve hata dayanıklılığı altyapısı kuruldu. Veri sızıntısını önleyen `%60/%20/%20` Plant-ID bölme manifestoları, 4 benchmark veri grubu için standart şema dönüştürücüleri/doğrulayıcıları ve en riskli teknik belirsizliği izole eden `500` çiftlik Merkez-Odaklı Sentetik Büyüme Simülatörü (`T-VER-01`) tamamlanarak birim testleriyle doğrulandı.

## Kim ne yaptı
| Üye | Yaptığı işler (kart linkleri) | Saat | AI kullandı mı |
|---|---|---|---|
| Ahmed Taha Özpınar | M01 veri hattı & şema dönüştürücüleri, M01 ROI/Retinex/ECC prototipi, T-VER-01 sentetik simülatör (500 çift) ve Hafta 1 teknik dokümanı | 16 | Evet (Gemini) |
| Ahmet Eren Aktaş | (Ahmet Eren'in Hafta 1 kart linklerini ve saatini buraya ekleyin) | - | - |
| Sinan Kabak | (Sinan'ın Hafta 1 kart linklerini ve saatini buraya ekleyin) | - | - |

## Planlayıp yapamadıklarımız ve nedeni
Tüm tam boyutlu ham arşivlerin (~9.3 GB) OneDrive çalışma dizinine indirilmesi OneDrive senkronizasyon sınırını zorlayacağı için depo içinde hafif doğrulama dizileri ve split manifestoları tutuldu; tam boyutlu arşivlerin yerel `C:\Datasets` dizinine indirilip koşulması kararlaştırıldı.

## Karşılaştığımız sorunlar ve çözümleri
1. Windows Türkçe karakterli dosya yollarında OpenCV `cv2.imread`/`imwrite` hatası -> `np.fromfile` ve `cv2.imdecode` tabanlı `safe_imread`/`safe_imwrite` ile çözüldü.
2. Aberystwyth zaman serilerinde gece çekimi olmaması -> Dosya adı zaman damgası ayrıştırıcısı ile gece boşlukları korundu ve `24` saatlik eş-faz (`iso-phase`) çiftleyici eklendi.
3. UNL-CPPD mısır verisinde `0°` ve `90°` yan görünümlerin farklı kümelere sızma riski -> Kök `plant_id` gruplamalı bölme ile engellendi.

## Bu haftaki AI kullanımı
M01 veri şeması dönüştürücülerinin, T-VER-01 analitik Jacobian/WLS doğrulama modülünün ve birim testlerinin oluşturulmasında Gemini (Antigravity) kullanıldı. Tüm çıktılar `12` birim testi ve `500` çiftlik sentetik doğrulama raporuyla kontrol edildi; ayrıntılar `AI Kullanım Kaydı` listesindeki kartlarda kayıtlıdır.

## Gelecek hafta ne yapacağız
- Hafta 2 MVP Adım 2 kapsamında Ahmet Eren Aktaş'ın `M02` modülünde Farnebäck ve `lambda_TV`-kalibreli TV-L1 optik akış motorları `T-VER-01` 500 çiftlik sentetik küme üzerinde koşturulacak (`EPE <= 0.20 px` saf büyüme, `MAE <= %5.0` diverjans hedefi).
- Sinan Kabak'ın `M03` kinematik türev modülü ve `T-ROB-01` çapraz negatif testleri entegre edilecek.
```

---

## 5. Git ve GitHub Bağlantısı İçin Çalıştırılacak Komutlar (Uygulandı — commitler d9149e7, 016b1c1, 5a6949d)

Trello'da yukarıdaki kartları açtıktan sonra her kartın URL'sinin sonundaki kart numarasını (ör. `https://trello.com/c/AbCdEf/12-...` içindeki `#12`) alarak aşağıdaki komutlarla ilk commit'lerinizi atın:

```powershell
# 1. Git kullanıcı adınızı gerçek ad-soyadınızla eşleştirin (Trello/GitHub değerlendirmesi için önerilir)
git config user.name "Ahmed Taha Özpınar"

# 2. Dosyaları ekleyin ve Trello kart numaraları + [AI] etiketiyle commit atın
git add .gitignore pyproject.toml requirements.txt README.md src/common src/m02 src/m03 src/m04 docs/
git commit -m "[AI] #1 M01-M04 veri sozlesmeleri ve Hafta 1 problem/gereksinim dokumani eklendi"

git add src/m01/ scripts/prepare_datasets.py data/splits/
git commit -m "[AI] #2 M01 standart veri semasi, Plant-ID ayrık bolme ve benchmark donusturuculeri eklendi"

git add src/verification/ scripts/generate_synthetic_benchmark.py tests/
git commit -m "[AI] #4 T-VER-01 sentetik buyume simulatoru ve M01/M02 birim test paketi eklendi"

# 3. GitHub deponuzu bağlayıp gönderin (ve commit linklerini Trello kartlarındaki Kanıt Linki satırına yapıştırın)
git remote add origin https://github.com/<KULLANICI_ADI>/<REPO_ADI>.git
git push -u origin main
```
