# Trello Hafta 2 İş Kartları, AI Kullanım Kaydı ve Haftalık Rapor — Ahmed Taha Özpınar

> **Çalışma ve Trello Kuralları Hatırlatması:**
> 1. Kartları, checklist işaretlemelerini ve yorumları **yalnızca kendi Trello hesabınızla (`Ahmed Taha Özpınar`)** girin.
> 2. `## Kart Bilgileri` bloğundaki satır adlarını ve sırasını değiştirmeyin.
> 3. İş bittiğinde kartı önce `İncelemede / Test` listesine taşıyın; **Ahmet Eren Aktaş** veya **Sinan Kabak** kontrol edip onay yorumu yazdıktan sonra `Tamamlandı` listesine alın.
> 4. Hafta sonunda board'u **`Print, export and share -> Export as JSON`** ile dışa aktarıp `GrupNo_Hafta2.json` adıyla kaydedin.

---

## 1. Ahmed Taha Özpınar — Hafta 2 İş Kartları

### İş Kartı 1 (Hafta 2)
- **Kart Başlığı:** `[Geliştirme] Gerçek KOMATSUNA RGB-D (300 kare) ve ChronoRoot NIR veri dönüşümü ile F01 kabul doğrulaması`
- **Etiketler:** `Geliştirme`, `Test`, `AI: Kod`, `AI: Araştırma`, `Öncelik: Yüksek`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kart Bilgileri
Hafta: 2
Sorumlu: Ahmed Taha Özpınar
Katkı Verenler: -
Tahmini Süre (saat): 5
Gerçek Süre (saat): 6
AI Kullanıldı: Evet
AI Aracı: Gemini
AI Katkı Oranı: %26-50
Kanıt Linki: https://github.com/0zpinar/BitirmeTezi/commit/efd26271a365cabb99180e43cc69c4ed65deac80

## Amaç
Proje raporunun Bölüm 2.1 ve Bölüm 3.1 (Gereksinim F01) hedefleri doğrultusunda gerçek KOMATSUNA 4B RGB-D (`5` bitki x `60` kare = `300` eşleşmeli RGB, 16-bit derinlik ve GT maske) ile ChronoRoot 2.0 NIR (`36` kare) veri setlerini indirip standart M01 şemasına dönüştürmek ve sızıntısız `dev/val/test` bölmeleri üzerinde `mIoU >= 0.92` ile gama parlaklık sapması `<= %5.0` kriterlerini doğrulamak.

## Yapılacaklar
- `scripts/prepare_datasets.py` içinde KOMATSUNA (`rgbd_plant`, `rgbd_label`, `rgbd_depth`) ve HuggingFace ChronoRoot 2.0 otomatik indirme/dönüştürme akışlarını tamamlamak
- Resmi `rgbd_readme.pdf` kalibrasyon sabiti (`0.124987 mm/birim`) ve saksı ROI kutularını (`KOMATSUNA_ROI_BOXES`) kullanarak 16-bit derinlik haritalarını milimetre birimine çevirmek
- `src/m01/preprocessing.py` içinde ExG + CIE L*a*b* segmentasyonunu yalnızca `dev` kümesinde kalibre edip `val` ve `test` kümelerinde sıfır değişiklikle sınamak
- `scripts/evaluate_m01_real_benchmark.py` betiğini yazarak `outputs/m01_week2_benchmark/komatsuna_f01_report.json` raporunu üretmek

## Nasıl Yapıldı
KOMATSUNA veri setindeki tam kare 16-bit derinlik görüntüleri ile kırpılmış RGB yaprak görüntüleri arasındaki koordinat farkı resmi kalibrasyon kutuları (`KOMATSUNA_ROI_BOXES`) üzerinden eşleştirildi ve `Z <= 0` sensör delikleri ile `3 px` sınır *flying pixel* bölgeleri temizlendi. Koyu renkli hidroponik sünger/plastik yüzeylerdeki düşük doygunluklu sensör gürültüsünün Otsu eşiklemesini yanıltmaması için fiziksel klorofil doygunluk koşulu (`hsv_sat >= 0.15`, `raw_exg >= 14.0`) yalnızca `dev` (`p03, p04, p05`) kümesine bakılarak belirlendi. Ardından `val` (`p02`) ve `test` (`p01`) kümelerinde hiçbir parametreye dokunulmadan değerlendirme koşturuldu; `dev` mIoU `0.9249`, `val` mIoU `0.9244`, genel mIoU `0.9223` ve gama (`1.38`) parlaklık sapması `%0.612` elde edildi.

## AI Kullanımı
Kullanıldı mı: Evet
Hangi araç: Gemini
Ne için kullanıldı: OpenCV renk uzayı dönüşümleri, HuggingFace veri çekme API yapısı ve F01 değerlendirme betiği iskeletinin sorulması.
Neden kullanıldı: Farklı veri kaynaklarının (16-bit PNG derinlik ve çoklu-etiket maskeleri) standart şemaya aktarımında OpenCV/NumPy fonksiyonlarını doğru parametrelerle kullanmak için.
AI'ın verdiği sonucu nasıl kontrol ettiniz, neyini değiştirdiniz: Yapay zekâya gerekli algoritmik adımları ve kodu sordum; gelen kodu doğrudan kopyalamak yerine satır satır okuyup çalışma mantığını anlayarak kendi kod tabanıma geçirdim. Kodu geçirirken iki önemli noktayı kendim uyarladım: (1) İlk çimlenme günlerinde bitki alanı `< %1` olan karelerde `InvalidFrameError` istisnasını gizlemek yerine `skipped_sub_1pct_pairs` sayacıyla şeffaf raporlayacak şekilde değiştirdim, (2) `test` kümesindeki (`p01`) yeşil su borusunun yarattığı Tip-2 sızıntısını görünce veri sızıntısı (test leakage) yapmamak adına eşik değerlerini değiştirmeden rapora şeffaf hata analizi olarak işledim.
Ayrıntılı kayıt: (AI Kullanım Kaydı listesindeki "[AI] Hafta 2 - Gemini - Gerçek KOMATSUNA F01 ve M02 Doğrulama Koşucusu" kartının linki)

## Sonuç ve Kanıt
- Kod dosyaları: `src/m01/preprocessing.py`, `scripts/prepare_datasets.py`, `scripts/evaluate_m01_real_benchmark.py`
- Deney raporu: `outputs/m01_week2_benchmark/komatsuna_f01_report.json` (`300` gerçek kare, genel `mIoU = 0.9223 >= 0.92`, gama sapması `%0.612 <= %5.0`).
```

---

### İş Kartı 2 (Hafta 2)
- **Kart Başlığı:** `[Test] M02 optik akış motorları için T-VER-01 kabul koşucusu, R01 basamaklama analizi ve Kontur-TPS B-Planı doğrulaması`
- **Etiketler:** `Geliştirme`, `Test`, `AI: Kod`, `AI: Araştırma`, `Öncelik: Yüksek`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kart Bilgileri
Hafta: 2
Sorumlu: Ahmed Taha Özpınar
Katkı Verenler: Ahmet Eren Aktaş (%20)
Tahmini Süre (saat): 5
Gerçek Süre (saat): 6
AI Kullanıldı: Evet
AI Aracı: Gemini
AI Katkı Oranı: %26-50
Kanıt Linki: https://github.com/0zpinar/BitirmeTezi/commit/c287eab8151e6ca88695d8db3e8fb8e9d18bdef0

## Amaç
Proje raporunun Bölüm 5.1 Adım 2 ve Bölüm 8.1 çapraz test sorumluluğu kapsamında, Ahmet Eren Aktaş'ın geliştireceği `M02` optik akış motorlarını (`Farnebäck`, `DualTVL1` ve `R01` B-Planı `Kontur-TPS`) hem prosedürel rozet hem gerçek KOMATSUNA yaprakları üzerinde otomatik denetleyen `M02AcceptanceReport` koşucusunu ve `R01` (yaprak merkezi/kenarı diverjans hata oranı `> 3x`) tetikleyicisini hazırlamak (Gereksinim F02, F03, R01).

## Yapılacaklar
- `src/verification/synthetic_simulator.py` içine `analyze_r01_aperture_staircasing` fonksiyonunu ekleyerek yaprak iç bölgesi ile kenar halkası arasındaki diverjans MSE oranını ve toprak sızıntısını ölçmek
- `src/verification/m02_harness.py` içinde `OpticalFlowEngineBase` uyumlu herhangi bir motoru `M01 -> M02 -> T-VER-01` boru hattında uçtan uca sınayan `evaluate_m02_engine_on_samples` koşucusunu yazmak
- `scripts/evaluate_m02_verification.py` içinde referans `Farnebäck`, `DualTVL1` (`opencv-contrib`) ve Shi-Tomasi + PyrLK + `RBFInterpolator(thin_plate_spline, degree=1)` tabanlı `R01` B-Planı motorlarını karşılaştırmak
- `tests/test_t_ver_01_simulator.py` içine gerçek yaprak havuzu yükleme ve `R01` tetikleyici birim testlerini eklemek

## Nasıl Yapıldı
Yaprak maskesi morfolojik erozyonla iç merkez (`center`) ve dış sınır halkası (`edge`) olarak ikiye ayrıldı; homojen dokuda sıfır hız üreten bozuk bir akış verildiğinde `center_to_edge_error_ratio > 3.0` koşulunun `r01_triggered = True` ürettiği birim testiyle garanti altına alındı. Ayrıca `SciPy` `RBFInterpolator` içinde `kernel="thin_plate_spline"` ve `degree=1` seçilerek doğrusal afin büyüme uzayının sıfır bükülme enerjisiyle korunması sağlandı. Koşucu gerçek KOMATSUNA yapraklarında çalıştırıldığında varsayılan `DualTVL1` (`lambda=0.08`, `medianFiltering=3`) motorunun birleşik eğilmede `EPE = 1.092 px <= 1.25 px` ile geçtiği ancak alt-piksel büyümede basamaklama (*staircasing*) nedeniyle diverjans hatasını yükselttiği nicel olarak kanıtlandı.

## AI Kullanımı
Kullanıldı mı: Evet
Hangi araç: Gemini
Ne için kullanıldı: `cv2.optflow.DualTVL1OpticalFlow_create` parametrelerinin, ileri-geri Lucas-Kanade (`calcOpticalFlowPyrLK`) filtrelemesinin ve `RBFInterpolator` ince plaka spline (TPS) kullanımının sorulması.
Neden kullanıldı: R01 B-Planındaki matematiksel TPS interpolasyonunu ve TV-L1 çağrısını `OpticalFlowEngineBase` sözleşmesine uygun biçimde kurgulamak için.
AI'ın verdiği sonucu nasıl kontrol ettiniz, neyini değiştirdiniz: Yapay zekâdan aldığım örnek kod parçalarını satır satır inceleyip matematiksel anlamını (özellikle TPS'te `degree=1` polinom teriminin neden sabit diverjans `2*alpha` ürettiğini ve ileri-geri akış hatası `fb_err < 0.35` eşiğini) kavrayarak kendi modülüme geçirdim. Kodu geçirirken aykırı köşe eşleşmelerinin spline yüzeyini bozduğunu fark edip `RBFInterpolator` öncesine `cv2.estimateAffine2D(..., cv2.RANSAC)` inlier budama adımını ve `test_r01_trigger_detection_and_m02_acceptance_harness` testini ekledim.
Ayrıntılı kayıt: (AI Kullanım Kaydı listesindeki "[AI] Hafta 2 - Gemini - Gerçek KOMATSUNA F01 ve M02 Doğrulama Koşucusu" kartının linki)

## Sonuç ve Kanıt
- Kod dosyaları: `src/verification/synthetic_simulator.py`, `src/verification/m02_harness.py`, `scripts/evaluate_m02_verification.py`, `tests/test_t_ver_01_simulator.py`
- Rapor çıktıları: `outputs/m02_week2_verification/m02_t_ver_01_r01_report.json` ve `outputs/t_ver_01_real_komatsuna/t_ver_01_report.json`
- Birim testleri: `pytest` -> tüm `T-VER-01` ve `R01` testleri geçti.
```

---

## 2. `AI Kullanım Kaydı` Listesine Açılacak Ayrı AI Kartı (Hafta 2 — Bölüm 7)

- **Kart Başlığı:** `[AI] Hafta 2 - Gemini - Gerçek KOMATSUNA F01 ve M02 Doğrulama Koşucusu`
- **Etiketler:** `AI: Kod`, `AI: Araştırma`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kim kullandı
Ahmed Taha Özpınar

## Hangi iş için
- [Geliştirme] Gerçek KOMATSUNA RGB-D (300 kare) ve ChronoRoot NIR veri dönüşümü ile F01 kabul doğrulaması
- [Test] M02 optik akış motorları için T-VER-01 kabul koşucusu, R01 basamaklama analizi ve Kontur-TPS B-Planı doğrulaması

## Hangi araç
Gemini

## Neden AI kullandınız
KOMATSUNA 16-bit derinlik/maske dizilerinin dönüşümünde, OpenCV `DualTVL1` varyasyonel optik akış API parametrelerinde ve R01 B-Planı olan Thin-Plate Spline (`RBFInterpolator`) interpolasyonunda doğru kütüphane kullanımını hızlıca öğrenip kendi mimarimize uyarlamak için kullandım.

## AI'a ne sordunuz
1. KOMATSUNA RGB-D veri setindeki tam kare 16-bit derinlik haritalarının saksı kırpımlarıyla hizalanması, `dev/val/test` ayrımına göre F01 (`mIoU` ve gama sapması) değerlendirme betiğinin nasıl kurulacağı.
2. `OpticalFlowEngineBase` arayüzüne uygun olarak `DualTVL1` ve Shi-Tomasi + PyrLK + Thin-Plate Spline (`RBFInterpolator`) akış hesaplayıcısının ve R01 merkez/kenar diverjans hata oranı ölçümünün nasıl kodlanacağı.

## AI ne cevap verdi
`prepare_datasets.py` için RGB-D dönüştürme mantığını, `evaluate_m01_real_benchmark.py` ölçüm yapısını ve `m02_harness.py` / `evaluate_m02_verification.py` içindeki `DualTVL1` ile `RBFInterpolator(kernel="thin_plate_spline", degree=1)` örnek kodlarını verdi.

## Cevabı nasıl kullandınız
- Yapay zekânın verdiği kodları doğrudan kopyala-yapıştır yapmadım; her fonksiyonun giriş-çıkış tensör boyutlarını ve matematiksel mantığını satır satır okuyup anlayarak projeye kendim geçirdim.
- Kodu anlayarak geçirirken şu değişiklikleri yaptım:
  1. KOMATSUNA koyu arka plan süngerinde sahte yeşil seçilmemesi için `HSV` doygunluk (`>= 0.15`) ve ham `ExG` (`>= 14.0`) alt sınırlarını yalnızca `dev` kümesinde kalibre ettim; `test` kümesindeki su borusu sızıntısını görsem de veri sızıntısı olmaması için eşiklere dokunmadım.
  2. Kontur-TPS akışında hatalı optik akış köşelerinin spline yüzeyini bükmesini engellemek için ileri-geri tutarlılık (`fb_err < 0.35`) yanına `RANSAC` afin inlier filtresi ekledim.
  3. M01 kabul koşucusunda `< %1` yaprak alanlı ilk çimlenme karelerinin sessizce yutulması yerine `skipped_sub_1pct_pairs` alanı ile JSON raporuna yazılmasını sağladım.

## Doğru olduğunu nasıl kontrol ettiniz
1. Gerçek KOMATSUNA (`300` kare) üzerinde `evaluate_m01_real_benchmark.py` çalıştırılarak `dev = 0.9249`, `val = 0.9244`, genel `mIoU = 0.9223 >= 0.92` ve gama sapması `%0.612 <= %5.0` çıktıları kontrol edildi.
2. Yapay olarak merkezi sıfırlanmış bozuk bir hız alanında `analyze_r01_aperture_staircasing` fonksiyonunun `r01_triggered = True` döndürdüğü `pytest` birim testiyle doğrulandı.
3. Gerçek KOMATSUNA yapraklarında `M01` ışık normalizasyonu açıldığında Farnebäck saf büyüme `EPE` hatasının `%36.4` düştüğü nicel olarak doğrulandı.

## Ne öğrendiniz
- `DualTVL1` optik akışta varsayılan `medianFiltering` ve yüksek `lambda_TV` değerlerinin büyük yaprak eğilmelerinde (`EPE = 1.09 px`) çok başarılı olurken, alt-piksel büyüme gradyanını basamaklayarak (*staircasing*) sıfıra yaklaştırdığını deneysel olarak gördüm.
- İnce plaka spline (`TPS`) interpolasyonunda `degree=1` afin polinom çekirdeği kullanıldığında doğrusal hız alanlarının bükülme enerjisi olmadan tam korunduğunu ve artık kendi başıma seyrek özniteliklerden yoğun hız alanı üretebildiğimi öğrendim.
```

---

## 3. `Haftalık Raporlar` Listesi İçin Hafta 2 Raporu Taslağı (Bölüm 8)

- **Kart Başlığı:** `Hafta 2 Raporu (GG.AA - GG.AA)` *(Akademik takvim tarih aralığını yazın)*

```markdown
## Bu hafta ne yaptık
Gerçek KOMATSUNA 4B RGB-D (`300` kare) ve ChronoRoot 2.0 NIR (`36` kare) benchmark dizileri indirilip standart M01 şemasına dönüştürüldü ve gerçek veri üzerinde `F01` kabul kriterleri (`mIoU = 0.9223 >= 0.92`, gama sapması `%0.612 <= %5.0`) doğrulandı. Ayrıca `M02` optik akış motorlarını sınayan `T-VER-01` & `R01` çapraz doğrulama koşucusu (`m02_harness.py`) ile `Farnebäck`, `DualTVL1` ve `Kontur-TPS` B-Planı karşılaştırma altyapısı tamamlandı.

## Kim ne yaptı
| Üye | Yaptığı işler (kart linkleri) | Saat | AI kullandı mı |
|---|---|---|---|
| Ahmed Taha Özpınar | Gerçek KOMATSUNA/ChronoRoot dönüşümü & F01 doğrulaması, M02 T-VER-01/R01 kabul koşucusu ve Kontur-TPS B-Planı doğrulaması | 12 | Evet (Gemini) |
| Ahmet Eren Aktaş | (Ahmet Eren'in Hafta 2 kart linklerini ve saatini ekleyin) | - | - |
| Sinan Kabak | (Sinan'ın Hafta 2 kart linklerini ve saatini ekleyin) | - | - |

## Planlayıp yapamadıklarımız ve nedeni
`DualTVL1` motorunun nihai `lambda_TV` hiperparametre kalibrasyonu, `src/m02/` somut modül entegrasyonuyla birlikte yürütüleceği için bu hafta referans parametrelerle (`lambda=0.08`) baz ölçümü alındı ve basamaklama etkisi belgelendi.

## Karşılaştığımız sorunlar ve çözümleri
1. KOMATSUNA koyu arka plan süngerinde düşük doygunluklu piksellerin Otsu eşiklemesine sızması -> Yalnızca `dev` kümesinde kalibre edilen `HSV S >= 0.15` ve `ExG >= 14` fiziksel klorofil filtresiyle çözüldü.
2. Küçük yapraklarda varsayılan `DualTVL1` basamaklama (*staircasing*) sorunu -> `R01` tanı metriği ve `RANSAC` destekli `Kontur-TPS` B-Planı referans motoru devreye alındı.

## Bu haftaki AI kullanımı
RGB-D şema dönüştürme, `DualTVL1` API kullanımı ve `SciPy` `RBFInterpolator` (TPS) yapısı Gemini'ye sorularak öğrenildi; kodlar doğrudan yapıştırılmayıp satır satır incelenerek ve `RANSAC` budaması / `dev-val-test` sızıntı korumaları eklenerek projeye geçirildi.

## Gelecek hafta ne yapacağız
- Gerçek Aberystwyth `2560x1920` çoklu-saksı tepsi kareleri üzerinde 20-saksı kırpma, `F01` çapraz genelleme ve `R05` ECC hizalama testleri koşturulacak.
- Hafta 3 `ADR-01` (`>= %40` sınır hatası düşüşü), `ADR-02` adaptif zaman adımı `k` ve `R02` `SNR` kanıt deneyleri ile `Hafta3_Mimari_ve_ADR_Kararlari.md` teslimatı tamamlanacak.
```

---

## 4. Hafta 2 İş Kartlarını Ayrı Ayrı Pushlamak İçin Komutlar

Trello'da Hafta 2 kartlarını açtıktan sonra kart URL'lerinin sonundaki kart numaralarını (`#<KART_NO>`) yazarak iki kartı ayrı ayrı commit + push yapabilirsiniz:

```powershell
# --- HAFTA 2 / İŞ KARTI 1 PUSH ---
git add .gitignore src/m01/preprocessing.py scripts/prepare_datasets.py scripts/evaluate_m01_real_benchmark.py data/splits/chronoroot_cvppp_split.json docs/Hafta1_Problem_Gereksinim_ve_Veri_Hatti.md docs/Trello_Hafta2_Kartlari_AhmedTahaOzpinar.md
git commit -m "[AI] #5 Gercek KOMATSUNA RGB-D ve ChronoRoot veri donusumu ile F01 dogrulamasi eklendi"
git push origin main
Write-Output "Hafta 2 Kart 1 Kanit Linki: https://github.com/0zpinar/BitirmeTezi/commit/$(git rev-parse HEAD)"

# --- HAFTA 2 / İŞ KARTI 2 PUSH ---
git add src/verification/__init__.py src/verification/synthetic_simulator.py src/verification/m02_harness.py scripts/generate_synthetic_benchmark.py scripts/evaluate_m02_verification.py tests/test_t_ver_01_simulator.py
git commit -m "[AI] #6 M02 T-VER-01 kabul kosucusu, R01 analizi ve Kontur-TPS B-Plani dogrulamasi eklendi"
git push origin main
Write-Output "Hafta 2 Kart 2 Kanit Linki: https://github.com/0zpinar/BitirmeTezi/commit/$(git rev-parse HEAD)"
```
