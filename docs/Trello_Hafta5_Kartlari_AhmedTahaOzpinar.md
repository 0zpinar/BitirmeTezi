# Trello Hafta 5 İş Kartları, AI Kullanım Kaydı ve Haftalık Rapor — Ahmed Taha Özpınar

> **Çalışma ve Trello Kuralları Hatırlatması:**
> 1. Kendi kartlarınızı, checklist işaretlemelerinizi ve yorumlarınızı **yalnızca kendi Trello hesabınızla (`Ahmed Taha Özpınar`)** girin.
> 2. `## Kart Bilgileri` bloğundaki satır adlarını ve sırasını **kesinlikle değiştirmeyin**.
> 3. İş bittiğinde kartı önce `İncelemede / Test` listesine taşıyın; **Ahmet Eren Aktaş** veya **Sinan Kabak** kontrol edip onay yorumu yazdıktan sonra `Tamamlandı` listesine alın. (Aynı şekilde Ahmet Eren Aktaş'ın `PR #2` ile birleştirilen `M02` kartına da `İncelemede / Test` listesinde kod inceleme/onay yorumu yazmayı unutmayın.)
> 4. `outputs/` klasörü `.gitignore` içinde olduğu için `outputs/week5_mvp/` altındaki 3 görsel çıktıyı (`mvp_kinematic_heatmap_panel.png`, `mvp_green_theorem_verification.png`, `mvp_24h_isophase_circadian_curve.png`) ve `mvp_summary_report.json` dosyasını **İş Kartı 2'ye doğrudan Ek (Attachment)** olarak yükleyin.
> 5. Hafta sonunda board'u **`Print, export and share -> Export as JSON`** ile dışa aktarıp `GrupNo_Hafta5.json` adıyla teslim edin.

---

## 1. Ahmed Taha Özpınar — Hafta 5 İş Kartları

### İş Kartı 1 (Hafta 5)
- **Kart Başlığı:** `[Geliştirme] M01 ADR-01 akış öncesi yumuşak ROI izolasyonu ve PR #2 M02 motorlarının gerçek yapraklarda T-VER-01 çapraz doğrulaması`
- **Etiketler:** `Geliştirme`, `Test`, `AI: Kod`, `AI: Araştırma`, `Öncelik: Yüksek`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kart Bilgileri
Hafta: 5
Sorumlu: Ahmed Taha Özpınar
Katkı Verenler: Ahmet Eren Aktaş (%20)
Tahmini Süre (saat): 4
Gerçek Süre (saat): 5
AI Kullanıldı: Evet
AI Aracı: Gemini
AI Katkı Oranı: %26-50
Kanıt Linki: https://github.com/0zpinar/BitirmeTezi/commit/200c422efa085839f39bb70f7f676d7b24899cca

## Amaç
Proje raporunun Bölüm 4.2 (`ADR-01` S2: akış öncesi + sonrası çift aşamalı ROI izolasyonu), Bölüm 4.2 (`ADR-04`) ve Bölüm 8.1 çapraz test sorumluluğu kapsamında; Ahmet Eren Aktaş'ın `PR #2` ile `main` dalına birleştirilen `FarnebackEngine` ve `TVL1Engine` sınıflarını gerçek Aberystwyth (`380x380`) yaprak dokuları üzerinde doğrulamak ve durağan saksı toprağındaki perlit/granül dokusunun yaprak kenarındaki optik akışı sıfıra çekmesini önlemek (Gereksinim `F01`, `F02`, `F03`).

## Yapılacaklar
- `src/m01/preprocessing.py` içine `ADR-01` (S2) kapsamında yaprak sınırında keskin türev uçurumu yaratmayan Gauss geçişli `neutralize_background_for_flow` fonksiyonunu ve `M01Config.pre_flow_roi_isolation` seçeneğini eklemek
- `src/verification/m02_harness.py` içinde sentetik/gerçek bükülme doğrulamasında `mask_t` ile birlikte `mask_t1` ve `eroded_mask_t` maskelerini tutarlı aktarmak ve `M02Output.confidence_map` haritasını `evaluate_flow_prediction` içine bağlamak
- `src/verification/synthetic_simulator.py` içinde `ADR-04` ağırlıklı En Küçük Kareler (WLS) diverjans hesabını `w(x,y) = (||grad I||_2 + 1) * C(x,y)` formülüyle güven haritası duyarlı hale getirmek
- `scripts/evaluate_m02_verification.py` içine `--include-merged-m02` bayrağını ekleyerek `PR #2` motorlarını gerçek Aberystwyth yaprak çiftlerinde sınamak

## Nasıl Yapıldı
Ahmet Eren Aktaş'ın `PR #2` ile geliştirdiği `FarnebackEngine` ve `TVL1Engine` sınıfları incelenip `main` dalına birleştirildikten sonra `24` gerçek Aberystwyth (`380x380`) rozet yaprağı üzerinde `T-VER-01` koşucusuyla test edildi. İlk entegrasyon testinde saksı toprağındaki yüksek kontrastlı beyaz perlit tanelerinin durağan kalması nedeniyle `DualTVL1` düzgünleştirme teriminin yaprak sınırındaki büyüme vektörlerini aşağı çektiği (`MAE ~ %8.4`) tespit edildi. Arka planı doğrudan siyaha (`0`) sıfırlamak yaprak kenarında yapay gradyan uçurumu ürettiği için, arka plan piksellerini yaprak ortalama parlaklığına `5 px` morfolojik-Gauss yumuşak alfa geçişiyle çeken `neutralize_background_for_flow` fonksiyonu geliştirildi ve `F01` parlaklık sapması metriğinin (`brightness_dev_pct`) bu nötrlemeden önce hesaplanması korundu. Böylece gerçek Aberystwyth yapraklarında `TVL1Engine` saf büyüme `EPE = 0.1599 px <= 0.20 px` (`-%94.27` hata düşüşü), birleşik eğilme `EPE = 0.5942 px <= 1.25 px` ve bağıl diverjans hatası `MAE = %0.81 <= %5.0` değerlerine ulaşarak tüm kabul kapılarını geçti.

## AI Kullanımı
Kullanıldı mı: Evet
Hangi araç: Gemini
Ne için kullanıldı: `TV-L1` varyasyonel optik akışta durağan arka plan dokusunun sınır hızını bastırma probleminin nasıl çözüleceğinin ve `ADR-04` güven ağırlıklı WLS entegrasyonunun nasıl kurulacağının sorulması.
Neden kullanıldı: Yaprak-toprak sınırında yeni bir yapay kenar gradyanı oluşturmadan akış öncesi ROI izolasyonunu matematiksel olarak doğru tasarlamak için.
AI'ın verdiği sonucu nasıl kontrol ettiniz, neyini değiştirdiniz: Kodlama sırasında Gemini'ye bu adımı nasıl yapacağımı sordum; paylaştığı yaklaşımı ve örnek kodları kopyala-yapıştır yapmadan satır satır okuyup mantığını anlayarak kendi modülüme kendim tekrar kodladım. Anlayarak tekrar kodlarken üç kritik noktayı fark edip kendim düzelttim: (1) Arka planı doğrudan `0` ile maskelemek yaprak sınırında sahte karanlık kenar oluşturup `TVL1Engine` ön-işlemesini bozduğu için arka planı yaprak içi ortalama renge Gauss geçişli alfa maskesiyle bağladım, (2) `M01Preprocessor.process` içinde `brightness_dev_pct` hesabını arka plan nötrleme adımının öncesine alarak `F01` parlaklık tanı metriğinin etkilenmemesini sağladım, (3) `m02_harness.py` içinde `TVL1Engine`'in maske tabanlı kaba ön-hizalamasının (`estimate_affine_from_masks`) doğru çalışması için `mask_t1` alanını da `sample.mask_t1` ile eşitledim.
Ayrıntılı kayıt: (AI Kullanım Kaydı listesindeki "[AI] Hafta 5 - Gemini - Uçtan Uca MVP Entegrasyonu, ADR-01 Yumuşak ROI ve Poligonal Green Doğrulaması" kartının linki)

## Sonuç ve Kanıt
- Kod dosyaları: `src/m01/preprocessing.py`, `src/m01/__init__.py`, `src/verification/m02_harness.py`, `src/verification/synthetic_simulator.py`, `scripts/evaluate_m02_verification.py`
- Doğrulama sonucu: Gerçek Aberystwyth `24` çift üzerinde `TVL1Engine` tüm `F02`, `F03` ve `0.0 px` toprak sızıntısı kapılarını geçti (`MAE = %0.805 <= %5.0`, `Saf EPE = 0.1599 px <= 0.20 px`); `FarnebackEngine` ise yerel pencere kısıtı nedeniyle `MAE = %23.97` vererek Rapor Tablo 3.3'teki hipotezi doğruladı.
```

---

### İş Kartı 2 (Hafta 5)
- **Kart Başlığı:** `[Geliştirme] Uçtan uca M01->M02->M03->M04 MVP boru hattı, B-spline Green teoremi doğrulaması ve Hafta 5 Ara Savunma Raporu`
- **Etiketler:** `Geliştirme`, `Test`, `Dokümantasyon`, `AI: Kod`, `AI: Araştırma`, `AI: Metin`, `Öncelik: Yüksek`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kart Bilgileri
Hafta: 5
Sorumlu: Ahmed Taha Özpınar
Katkı Verenler: Ahmet Eren Aktaş (%20), Sinan Kabak (%20)
Tahmini Süre (saat): 6
Gerçek Süre (saat): 7
AI Kullanıldı: Evet
AI Aracı: Gemini
AI Katkı Oranı: %26-50
Kanıt Linki: https://github.com/0zpinar/BitirmeTezi/commit/d89c5f5695d9c6e75b087bfbd5cbd2b01aeaf42d

## Amaç
Proje raporunun Bölüm 5.1 Adım 5 (Hafta 5 Ara Savunma MVP'si), Bölüm 8.2 (5. Hafta Kilometre Taşı) ve Bölüm 3.1 (`F03`, `F05`, `Q01`, `ADR-04`) gereksinimleri doğrultusunda; üç ekip üyesinin modüllerini (`M01 -> M02 -> M03 -> M04`) tek komutla uçtan uca koşturup gerçek bitki serilerinden (`KOMATSUNA` RGB-D ve `Aberystwyth` gece boşluklu RGB) perspektif düzeltmeli 4B diverjans ısı haritası, örtüşmeyen üst yapraklarda B-spline/poligonal Green teoremi sınır akısı (`>= %95` uyum), 24 saatlik eş-faz sirkadiyen büyüme eğrisi ve `%100` deterministik (`SHA-256`) rapor üreten MVP boru hattını ve Ara Savunma Raporunu tamamlamak.

## Yapılacaklar
- `src/verification/mvp_pipeline.py` içinde `SceneFlow4DM02Adapter` (`M02` + `4B RANSAC dz_Lag` + `Q01` piramit ölçekleme), `MVP4DKinematicsAnalyzer` (`M03` + 4B perspektif/eğim telafisi + `WARN_LOW_CONFIDENCE` & `R06` budanmış medyan) ve `DeterministicMVPReporter` (`M04` `NaN/Inf` koruması + `SHA-256` deterministik JSON/CSV) sınıflarını kodlamak
- Örtüşmeyen üst yapraklarda ızgara merdiven (*staircase*) yanlılığını gideren periyodik kübik B-spline sınır akısı ve işaretli üçgenleme Gauss-Legendre alan integrali (`compute_polygonal_green_boundary_flux`) doğrulamasını geliştirmek
- `scripts/run_week5_mvp.py` tek komutlu CLI aracını yazarak 3 PNG görsel çıktıyı (4 panelli kinematik ısı haritası, Green teoremi uyum grafiği, gece boşluğu kesikli çizgili 24sa eş-faz sirkadiyen eğri), `F05` (`seed=42`) tekrarlanabilirlik kanıtını ve `Q01` (`1024x1024 px`) gecikme ölçümünü üretmek
- `tests/test_week5_mvp_pipeline.py` entegrasyon/sistem testlerini yazıp tüm depoda `59/59` `pytest` başarısını doğrulamak ve `docs/Hafta5_Uctan_Uca_MVP_ve_Ara_Savunma_Raporu.md` raporunu hazırlamak

## Nasıl Yapıldı
`src/common/contracts.py` içindeki resmi veri sözleşmeleri (`RawFramePair -> M01Output -> M02Output -> M03Output`) üzerinden tüm ekip modülleri tek boru hattında birleştirildi. Yaprak dışında sıfırlanan hız alanının sınır türevinde sıçrama yaratmaması için `cv2.distanceTransformWithLabels` ile en yakın yaprak hızını dışarı uzatan `extrapolate_flow_outside_mask` adımı eklendi. Örtüşmeyen üst yaprak loblarında `ADR-04` ve `R01` C-Planı gereği periyodik kübik B-spline (`scipy.interpolate.splprep`) konturu uyduruldu; kontur kenarlarında 2-noktalı Gauss-Legendre çizgi integrali `oint (u dy - v dx)` ile aynı sürekli B-spline poligonunun radyal Gauss-Legendre alan integrali `iint (div V) dA` karşılaştırıldı ve gerçek `komatsuna_p03` serisinde `%98.91`, `psi_tray01_pot_01` serisinde `%99.77` (`>= %95`) uyum elde edildi. Gece boşluklu Aberystwyth serisinde `M01`'in atladığı gece aralıkları grafikte kesikli çizgiyle gösterilip `I_t -> I_{t+24sa}` eş-faz net büyümesi doğrudan hesaplandı. `1024x1024` HD karelerde kaba-ince piramit ölçeklemesi (`max_flow_dim=640`) ile p95 gecikme `Farnebäck = 1.052 sn`, `TV-L1 = 1.516 sn` (`<= 1.80 sn`) seviyesinde tutuldu ve `seed=42` ile ardışık 2 koşuda JSON/CSV çıktılarının `%100` aynı `SHA-256` özetini verdiği kanıtlandı.

## AI Kullanımı
Kullanıldı mı: Evet
Hangi araç: Gemini
Ne için kullanıldı: Periyodik B-spline kontur uydurma ile Green teoremi çizgi/alan kuadratürünün nasıl hesaplanacağının, OpenCV tabanlı 4 panelli ısı haritası/kesikli çizgi görselleştirmesinin nasıl yapılacağının sorulması ve Ara Savunma Raporu şablon düzeni.
Neden kullanıldı: Pikselli yaprak maskelerindeki merdiven (*staircase*) çevre hatasını matematiksel kuadratürle ortadan kaldırmak ve harici GUI kütüphanesi gerektirmeden deterministik PNG/JSON/CSV çıktıları üretmek için.
AI'ın verdiği sonucu nasıl kontrol ettiniz, neyini değiştirdiniz: Gemini'ye her alt problemin (B-spline Green integrali, en yakın piksel hız uzatması ve çok panelli OpenCV çizimi) nasıl yapılacağını sordum; verdiği kodları doğrudan alıp yapıştırmak yerine algoritmik ve matematiksel mantığını kavrayarak kendi ellerimle baştan kodladım. Kodlarken karşılaştığım üç önemli sorunu bizzat analiz edip çözdüm: (1) Alan integralini `cv2.fillPoly` ile ayrık piksel maskesi üzerinden topladığımda sınır piksellerinin ayrıklaşması nedeniyle çizgi integraline göre `~%4` sapma oluştuğunu gördüm; bunu çözmek için aynı B-spline çokgeni üzerinde işaretli üçgenleme + radyal 2D Gauss-Legendre kuadratürü (`_integrate_divergence_over_polygon`) kurarak uyumu `%98.91 – %99.77`'ye çıkardım, (2) Kinect `Z == 0` tekil sensör deliklerinin yaprak konturunu içeriden parçalamaması için bağlı bileşen bazlı güven oranı filtrelemesi (`>= %40` güvenilir lob seçimi + morfolojik kapama) ekledim, (3) `1024x1024` HD karelerde `TVL1Engine`'in `1.8 sn` sınırını aşmaması için `SceneFlow4DM02Adapter` içine `max_flow_dim=640` piramit ölçekleme ve yer değiştirme vektörünü `(w/sw, h/sh)` oranıyla geri ölçekleme adımı ekledim.
Ayrıntılı kayıt: (AI Kullanım Kaydı listesindeki "[AI] Hafta 5 - Gemini - Uçtan Uca MVP Entegrasyonu, ADR-01 Yumuşak ROI ve Poligonal Green Doğrulaması" kartının linki)

## Sonuç ve Kanıt
- Kod ve dokümanlar: `src/verification/mvp_pipeline.py`, `src/verification/__init__.py`, `scripts/run_week5_mvp.py`, `tests/test_week5_mvp_pipeline.py`, `docs/Hafta5_Uctan_Uca_MVP_ve_Ara_Savunma_Raporu.md`, `README.md`
- Üretilen MVP kanıtları (karta Ek olarak yüklendi): `outputs/week5_mvp/mvp_summary_report.json` (`SHA-256: 2ee268b9...`, `%100` deterministik), `mvp_timeseries_metrics.csv`, `mvp_kinematic_heatmap_panel.png`, `mvp_green_theorem_verification.png` (`%98.91` uyum), `mvp_24h_isophase_circadian_curve.png`
- Otomatik test paketi: `.\.venv\Scripts\pytest.exe` -> `59/59 passed` (`%100`).
- Düzeltme commit'i (Q01 donanım kaydı & Green X ekseni): https://github.com/0zpinar/BitirmeTezi/commit/6cdbc452d98a5f1d692dec980ae1e7607c18f057
```

---

## 2. `AI Kullanım Kaydı` Listesine Açılacak Ayrı AI Kartı (Hafta 5 — Bölüm 7)

- **Kart Başlığı:** `[AI] Hafta 5 - Gemini - Uçtan Uca MVP Entegrasyonu, ADR-01 Yumuşak ROI ve Poligonal Green Doğrulaması`
- **Etiketler:** `AI: Kod`, `AI: Araştırma`, `AI: Metin`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kim kullandı
Ahmed Taha Özpınar

## Hangi iş için
- [Geliştirme] M01 ADR-01 akış öncesi yumuşak ROI izolasyonu ve PR #2 M02 motorlarının gerçek yapraklarda T-VER-01 çapraz doğrulaması
- [Geliştirme] Uçtan uca M01->M02->M03->M04 MVP boru hattı, B-spline Green teoremi doğrulaması ve Hafta 5 Ara Savunma Raporu

## Hangi araç
Gemini

## Neden AI kullandınız
5. hafta Ara Savunma MVP teslimatı kapsamında `M01 -> M02 -> M03 -> M04` modüllerini birleştirirken; `TV-L1` sınır akışını bozan durağan toprak dokusunu yumuşak geçişle nötrleme yöntemini, örtüşmeyen üst yapraklarda B-spline/poligonal Green teoremi sınır akısı hesabını (`oint u dy - v dx`) ve deterministik raporlama/görselleştirme yapısının nasıl kurulacağını öğrenmek, mantığını tam olarak anlayıp kendi ellerimle projeye kodlamak ve 5. hafta sonunda eksik kontrolü yapmak için kullandım.

## AI'a ne sordunuz
1. Gerçek saksı toprağındaki durağan dokunun `TV-L1` optik akışta yaprak sınırı hızını sıfıra çekmesini, yaprak kenarında yapay karanlık uçurum oluşturmadan (`ADR-01` S2) nasıl engelleyebileceğim.
2. Pikselli ikili yaprak maskelerinde merdiven (*staircase*) çevre hatasına düşmeden periyodik B-spline konturu (`scipy.interpolate.splprep`) ve Green teoremi çizgi/alan integrallerinin nasıl hesaplanacağı; ayrıca `cv2.distanceTransformWithLabels` ile sınır dışına hız uzatmasının nasıl yapılacağı.
3. 5. hafta görevlerini tamamladıktan sonra proje raporundaki Ara Savunma MVP kriterlerine göre eksik kalıp kalmadığının kontrol edilmesi.

## AI ne cevap verdi
Gauss bulanıklaştırmalı alfa geçişiyle arka plan nötrleme fikrini, `splprep/splev` ile kapalı periyodik kübik B-spline eğrisi uydurup kenarlar üzerinde sayısal çizgi integrali alma yöntemini, `distanceTransformWithLabels` 1-tabanlı etiket eşlemesini ve 4 panelli OpenCV görselleştirme / Ara Savunma Raporu düzenini açıklayan örnek yapılar sundu.

## Cevabı nasıl kullandınız
- Kodlama boyunca yapay zekâya ilgili algoritmaları nasıl yapacağımı sordum; verdiği kodları hiçbir zaman doğrudan kopyala-yapıştır yapmadım, her bir formülü ve fonksiyon adımını satır satır okuyup çalışma mantığını kavrayarak kendi kod tabanımıza kendim tekrar kodladım.
- Kodu anlayarak kendim yazdığım için uygulama sırasında ortaya çıkan şu uç durumları ve eksikleri fark edip bizzat çözdüm:
  1. **Alan İntegrali Merdiven Yanlılığı:** B-spline çizgi integrali sürekli sınır üzerinde çalışırken alan integralini `cv2.fillPoly` ile piksel ızgarasında toplamanın kenarlarda `~%4` uyumsuzluk bıraktığını tespit ettim; bunun yerine aynı B-spline çokgenini merkezden işaretli üçgenlere bölüp radyal 2-noktalı Gauss-Legendre kuadratürü (`_integrate_divergence_over_polygon`) yazarak konveks olmayan yaprak loblarında dahi `%98.91 – %99.77` tam uyum elde ettim.
  2. **F01 Tanı Metriğinin Korunması:** `M01Preprocessor.process` içinde arka plan nötrlendiğinde `brightness_dev_pct` metriğinin değişmemesi için parlaklık sapması ölçümünü `neutralize_background_for_flow` çağrısının öncesine yerleştirdim.
  3. **Kinect Delikleri ve Q01 HD Gecikme Kısıtı:** Tekil `Z == 0` sensör deliklerinin Green konturunu bölmemesi için bağlı bileşen bazlı güven seçimi (`>= %40` güvenilir lob + morfolojik kapama) kurdum ve `1024x1024 px` karelerde `Q01 <= 1.8 sn` şartını sağlamak üzere `SceneFlow4DM02Adapter` içine `max_flow_dim=640` kaba-ince piramit ölçeklemesi ekledim.

## Doğru olduğunu nasıl kontrol ettiniz
1. Sentetik doğrusal hız alanı (`div V = 0.050 saat^-1`) + kısmi yaprak örtüşmesi senaryosunda `test_f03_adr04_polygonal_bspline_green_theorem_on_non_overlapping_leaves` birim testiyle Green sınır akısı uyumunun `>= %97` ve sınır büyüme hızı bağıl hatasının `<= %3` olduğunu doğruladım.
2. Gerçek Aberystwyth yapraklarında `PR #2` `TVL1Engine` motorunun `Saf EPE = 0.1599 px <= 0.20 px`, `Eğilme EPE = 0.5942 px <= 1.25 px` ve `MAE = %0.81 <= %5.0` verdiğini doğruladım.
3. `.\.venv\Scripts\python.exe scripts/run_week5_mvp.py` komutunu koşturarak `seed=42` altında 2 ardışık çalışmanın bit-bit aynı `SHA-256` özetini ürettiğini (`F05`), `1024x1024` p95 süresinin `1.052 sn / 1.516 sn <= 1.80 sn` kaldığını (`Q01`) ve tüm depoda `59/59` `pytest` testinin geçtiğini kontrol ettim.

## Ne öğrendiniz
- Pikselli ikili maskelerde kontur uzunluğunun ızgara merdiven (*staircase*) etkisi yüzünden gerçek Öklid çevresinden daima büyük çıktığını; Green teoremi ($\iint_\Omega \nabla\cdot\mathbf{V}\,dA = \oint_{\partial\Omega} u\,dy - v\,dx$) doğrulamasında hem sınır hem alan integralinin aynı sürekli B-spline poligonu üzerinde Gauss-Legendre kuadratürüyle hesaplanması gerektiğini uygulamalı olarak öğrendim.
- Varyasyonel optik akışta (`DualTVL1`) arka planı keskin biçimde sıfırlamak yerine yaprak ortalama parlaklığına yumuşak alfa geçişiyle nötrlemenin sınır gradyan sıçramasını önleyerek yaprak içi diverjans doğruluğunu dramatik biçimde (`MAE: %8.4 -> %0.81`) iyileştirdiğini öğrendim.
```

---

## 3. `Haftalık Raporlar` Listesi İçin Hafta 5 Raporu Taslağı (Bölüm 8)

- **Kart Başlığı:** `Hafta 5 Raporu (GG.AA - GG.AA)` *(Akademik takvim tarih aralığını yazın)*

```markdown
## Bu hafta ne yaptık
Projenin 5. hafta Ara Savunma MVP kilometre taşı kapsamında; Ahmet Eren Aktaş'ın `PR #2` ile tamamladığı `M02` optik akış motorları (`FarnebackEngine`, `TVL1Engine`), Sinan Kabak'ın `M03` kinematik türev operatörleri ve Ahmed Taha Özpınar'ın `M01` ön-işleme / 4B derinlik modülleri resmi veri sözleşmeleri üzerinden tek komutlu uçtan uca boru hattında (`scripts/run_week5_mvp.py`) birleştirildi. Gerçek `KOMATSUNA` (`RGB-D`, 10 gün) ve `Aberystwyth` (`RGB`, gece boşluklu) serilerinde perspektif düzeltmeli 4B diverjans ısı haritası, B-spline/poligonal Green teoremi sınır akısı (`%98.91` ve `%99.77 >= %95` uyum), 24 saatlik eş-faz sirkadiyen büyüme eğrisi, `F05` `%100` `SHA-256` tekrarlanabilirlik kanıtı, `Q01` HD gecikme doğrulaması (`<= 1.80 sn`) ve `Hafta5_Uctan_Uca_MVP_ve_Ara_Savunma_Raporu.md` teslimatı eksiksiz tamamlanarak `59/59` otomatik test geçirildi.

## Kim ne yaptı
| Üye | Yaptığı işler (kart linkleri) | Saat | AI kullandı mı |
|---|---|---|---|
| Ahmed Taha Özpınar | M01 ADR-01 yumuşak ROI izolasyonu & PR #2 M02 çapraz doğrulaması, M01->M02->M03->M04 uçtan uca MVP boru hattı, B-spline Green doğrulaması ve Hafta 5 Ara Savunma Raporu | 12 | Evet (Gemini) |
| Ahmet Eren Aktaş | M02 Farnebäck & TV-L1 ortak arayüzü, parlama giderme, kaba-ince ön-hizalama ve güven haritası entegrasyonu (PR #2) + (Ahmet Eren'in Hafta 5 kart linklerini ekleyin) | - | Evet |
| Sinan Kabak | (Sinan'ın Hafta 5 kart linklerini ve saatini buraya ekleyin) | - | - |

## Planlayıp yapamadıklarımız ve nedeni
5. hafta Ara Savunma MVP kapsamında planlanan tüm modül birleştirmeleri, kabul kapıları (`F01`, `F02`, `F03`, `F05`, `Q01`, `Q02`, `ADR-01..04`) ve Ara Savunma Raporu eksiksiz tamamlandı; ertelenen iş bulunmamaktadır.

## Karşılaştığımız sorunlar ve çözümleri
1. Gerçek Aberystwyth saksı toprağındaki durağan beyaz perlit dokusunun `TVL1Engine` sınır akışını aşağı çekerek diverjans hatasını `%8.4`'e çıkarması -> `M01`'de arka planı yaprak ortalama parlaklığına Gauss geçişli alfa ile nötrleyen `neutralize_background_for_flow` (`ADR-01` S2) geliştirildi ve `TVL1Engine` hatası `%0.81` (`<= %5.0`) seviyesine düşürüldü.
2. Ayrık piksel maskesinde (`cv2.fillPoly`) hesaplanan Green teoremi alan integralinin merdiven (*staircase*) etkisiyle çizgi integralinden `~%4` sapması -> Örtüşmeyen üst yaprak sınırına periyodik kübik B-spline uydurulup hem çizgi hem alan integrali aynı sürekli poligon üzerinde Gauss-Legendre kuadratürüyle hesaplanarak uyum `%98.91 – %99.77` düzeyine çıkarıldı.
3. `1024x1024` HD çözünürlükte yoğun `TV-L1` akış süresinin artması -> `SceneFlow4DM02Adapter` içine `max_flow_dim=640` kaba-ince piramit ölçeklemesi eklenerek uçtan uca p95 süre `1.516 sn <= 1.80 sn` (`Q01`) sınırının altına çekildi.

## Bu haftaki AI kullanımı
Uçtan uca MVP entegrasyonunda `ADR-01` yumuşak arka plan nötrleme, periyodik B-spline Green kuadratürü ve çok panelli OpenCV görselleştirmelerinin nasıl yapılacağı Gemini'ye soruldu; alınan örnek yaklaşımlar doğrudan kopyalanmayıp matematiksel ve algoritmik mantığı anlaşılarak sıfırdan tekrar kodlandı ve B-spline işaretli üçgenleme kuadratürü ile `Q01` piramit ölçekleme iyileştirmeleri bizzat eklendi.

## Gelecek hafta ne yapacağız
- **Hafta 6–7 Kilometre Taşı:** Derin öğrenme tabanlı alternatif optik akış yöntemi (`Yöntem B: RAFT + 4B Sahne Akışı` ve `R03` B-Planı) entegre edilerek `Yöntem A (TV-L1)` ile aynı veri ve donanımda adil karşılaştırması yapılacak; ayrıca kuraklık zaman serilerinde (`OPPD`, kontrollü turgor-kloroz sönümleme serisi ve `UNL-CPPD` yan sarkma `gamma = 0` modu) çift-modlu sirkadiyen stres indeksinin (`F04`: renk sararmasından `>= 24 saat` önce erken tespit ve `F1 >= 0.88`) doğrulaması yürütülecek.
```

---

## 4. Hafta 5 İş Kartlarını Ayrı Ayrı Pushlamak İçin Komutlar

Trello'da Hafta 5'in iki iş kartını açtıktan sonra URL sonundaki kart numaralarını (`#<KART_NO>`, ör. `#11` ve `#12`) yazarak aşağıdaki komutlarla **hiçbir dosya çakışması olmadan** ayrı ayrı commit ve push yapabilirsiniz:

```powershell
# --- HAFTA 5 / İŞ KARTI 1 PUSH ---
git add src/m01/__init__.py src/m01/preprocessing.py src/verification/m02_harness.py src/verification/synthetic_simulator.py scripts/evaluate_m02_verification.py
git commit -m "[AI] #11 M01 ADR-01 yumusak ROI izolasyonu ve PR #2 M02 T-VER-01 capraz dogrulamasi eklendi"
git push origin main
Write-Output "Hafta 5 Kart 1 Kanit Linki: https://github.com/0zpinar/BitirmeTezi/commit/$(git rev-parse HEAD)"

# --- HAFTA 5 / İŞ KARTI 2 PUSH ---
git add src/verification/mvp_pipeline.py src/verification/__init__.py scripts/run_week5_mvp.py tests/test_week5_mvp_pipeline.py docs/Hafta5_Uctan_Uca_MVP_ve_Ara_Savunma_Raporu.md docs/Trello_Hafta5_Kartlari_AhmedTahaOzpinar.md README.md
git commit -m "[AI] #12 Hafta 5 uctan uca MVP boru hatti, B-spline Green dogrulamasi ve Ara Savunma Raporu eklendi"
git push origin main
Write-Output "Hafta 5 Kart 2 Kanit Linki: https://github.com/0zpinar/BitirmeTezi/commit/$(git rev-parse HEAD)"
```
