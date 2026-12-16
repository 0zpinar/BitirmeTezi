# Trello Hafta 4 İş Kartları, AI Kullanım Kaydı ve Haftalık Rapor — Ahmed Taha Özpınar

> **Çalışma ve Trello Kuralları Hatırlatması:**
> 1. Kendi kartlarınızı, checklist işaretlemelerinizi ve yorumlarınızı **yalnızca kendi Trello hesabınızla (`Ahmed Taha Özpınar`)** girin.
> 2. `## Kart Bilgileri` bloğundaki satır adlarını ve sırasını **kesinlikle değiştirmeyin**.
> 3. İş bittiğinde kartı önce `İncelemede / Test` listesine taşıyın; **Ahmet Eren Aktaş** veya **Sinan Kabak** kontrol edip onay yorumu yazdıktan sonra `Tamamlandı` listesine alın. (Aynı şekilde Sinan Kabak'ın PR #1 ile birleştirilen `M03` kartına da `İncelemede / Test` listesinde inceleme onay yorumu yazmayı unutmayın.)
> 4. `outputs/` klasörü `.gitignore` içinde olduğu için `outputs/week4_4d_komatsuna/komatsuna_circadian_wave.png` grafiğini **İş Kartı 2'ye doğrudan görsel ek (Attachment)** olarak yükleyin.
> 5. Hafta sonunda board'u **`Print, export and share -> Export as JSON`** ile dışa aktarıp `GrupNo_Hafta4.json` adıyla teslim edin.

---

## 1. Ahmed Taha Özpınar — Hafta 4 İş Kartları

### İş Kartı 1 (Hafta 4)
- **Kart Başlığı:** `[Geliştirme] M01 ADR-03 arka plan derinlik çıpalama, z0 kalibrasyonu ve 10-günlük şeffaf zaman serisi yürütücüsü`
- **Etiketler:** `Geliştirme`, `Test`, `AI: Kod`, `AI: Araştırma`, `Öncelik: Yüksek`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kart Bilgileri
Hafta: 4
Sorumlu: Ahmed Taha Özpınar
Katkı Verenler: -
Tahmini Süre (saat): 5
Gerçek Süre (saat): 5
AI Kullanıldı: Evet
AI Aracı: Gemini
AI Katkı Oranı: %26-50
Kanıt Linki: https://github.com/0zpinar/BitirmeTezi/commit/fe218c81981d92e2567b50ef816d81778f116391

## Amaç
Proje raporunun Bölüm 3.2, Bölüm 4.2 (`ADR-03`), Bölüm 5.1 Adım 4 ve Bölüm 7 (`R04` B-Planı) hedefleri kapsamında; saf RGB veya ölçek kaymalı (flicker) derinlik haritalarını durağan saksı/toprak pikselleri üzerinden ilk kareye çıpalamak (`Z*_{t+1} = s * Z_{t+1} + d`), ilk 48 saatlik kalibrasyon periyodundan referans kamera-bitki mesafesini (`z0 [mm]`) sabitlemek ve 10 günlük serilerde çimlenme öncesi (`< %1` alan) geçersiz kareleri gizlemeden şeffaf biçimde raporlayan zaman serisi yürütücüsünü geliştirmek.

## Yapılacaklar
- `src/m01/depth_anchoring.py` içinde `estimate_reference_z0_mm`, `anchor_relative_depth_to_background` (`ADR-03` En Küçük Kareler + MAD aykırı değer budama) ve `run_m01_timeseries` fonksiyonlarını kodlamak
- `src/m01/preprocessing.py` içinde `R05` kamera hizalaması aktifken `depth_t1` derinlik haritasını da `INTER_NEAREST | WARP_INVERSE_MAP` ile hizalamak ve `z0_mm` tanılama çıktısını üretmek
- `src/m01/tray_cropper.py` içinde `ORB` geri-çekilme (fallback) dönüşüm matrisini `ECC` ters eşleme yönüyle (`invertAffineTransform`) tam uyumlu hale getirmek
- `tests/test_m01_pipeline.py` içinde `test_week4_adr03_depth_anchoring_and_transparent_timeseries_runner` birim testini doğrulamak

## Nasıl Yapıldı
Monoküler derinlik tahmini veya pozlama kaynaklı derinlik kaymalarında kareler arası ölçek (`s`) ve ofset (`d`) farkını gidermek için bitki birleşim maskesi `6 px` morfolojik koruma bandıyla genişletildi ve yalnızca durağan saksı/zemin pikselleri üzerinde merkezlenmiş En Küçük Kareler + 3 adımlı iteratif `MAD` (Medyan Mutlak Sapma) çözücüsü kuruldu. Ayrıca `M01Preprocessor.process` içinde RGB görüntüsü kamera titremesine karşı hizalandığında 16-bit derinlik haritasının hizasız kalmaması için aynı matris `cv2.INTER_NEAREST` ile derinlik kanalına da uygulandı (böylece `Z <= 0` deliklerinin doğrusal enterpolasyonla sahte milimetre değerlerine bulanması önlendi). 10 günlük seri yürütücüsünde ise ilk 48 saatteki sağlıklı karelerden medyan `sequence_z0_mm` hesaplanıp kilitlendi ve `< %1` yaprak alanlı erken fide adımları `SkippedStepRecord` listesinde şeffaf biçimde tutuldu.

## AI Kullanımı
Kullanıldı mı: Evet
Hangi araç: Gemini
Ne için kullanıldı: `ADR-03` arka plan referanslı doğrusal derinlik çıpalama (`Z* = s*Z + d`) denkleminin gürbüz (outlier-dayanıklı) çözümü ve zaman serisi yürütücü yapısının nasıl kurulacağının sorulması.
Neden kullanıldı: Derinlik sensörü sıçramalarından etkilenmeyen ağırlıklı/iteratif En Küçük Kareler yapısını ve OpenCV derinlik hizalama bayraklarını doğru kurgulamak için.
AI'ın verdiği sonucu nasıl kontrol ettiniz, neyini değiştirdiniz: Gemini'ye bu adımların nasıl yapılacağını sordum; attığı kod örneklerini doğrudan kopyala-yapıştır yapmak yerine satır satır okuyup matematiksel mantığını anlayarak kendi modülüme kendim kodladım. Kodlama sırasında üç kritik detayı fark edip kendim uyarladım: (1) Ham `np.linalg.lstsq` doğrudan uygulandığında `45 mm` sensör sıçramaları ölçeği bozduğu için merkezlenmiş koordinatlarda iteratif `MAD` budaması ve düz zeminlerde (`std <= 1.5 mm`) medyan oran koruması ekledim, (2) `depth_t1` hizalamasında `INTER_LINEAR` yerine `INTER_NEAREST | WARP_INVERSE_MAP` kullanarak `Z = 0` sensör deliklerinin yaprak kenarına sızmasını engelledim, (3) `tray_cropper.py` içindeki `ORB` yedek matrisinin yönünü `cv2.invertAffineTransform` ile `ECC` sözleşmesine eşitledim.
Ayrıntılı kayıt: (AI Kullanım Kaydı listesindeki "[AI] Hafta 4 - Gemini - ADR-03 Derinlik Çıpalama ve 4B KOMATSUNA Zaman Serisi" kartının linki)

## Sonuç ve Kanıt
- Kod dosyaları: `src/m01/depth_anchoring.py`, `src/m01/preprocessing.py`, `src/m01/tray_cropper.py`, `tests/test_m01_pipeline.py`
- Deney kanıtı: Yapay `1.35x` ölçek + `+42 mm` ofset bozulmasında arka plan derinlik `RMSE` hatası `243.229 mm`'den `1.680 mm`'ye (`< 1.8 mm`) indirildi (`komatsuna_4d_timeseries_report.json`).
- Birim testi: `test_week4_adr03_depth_anchoring_and_transparent_timeseries_runner` geçti.
```

---

### İş Kartı 2 (Hafta 4)
- **Kart Başlığı:** `[Test] 4B (RGB-D) Lagrangian dz + RANSAC yaprak düzlemi doğrulaması (T-VER-01-4D) ve 10-günlük KOMATSUNA sirkadiyen büyüme serisi`
- **Etiketler:** `Geliştirme`, `Test`, `AI: Kod`, `AI: Araştırma`, `Öncelik: Yüksek`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kart Bilgileri
Hafta: 4
Sorumlu: Ahmed Taha Özpınar
Katkı Verenler: Sinan Kabak (%15)
Tahmini Süre (saat): 6
Gerçek Süre (saat): 6
AI Kullanıldı: Evet
AI Aracı: Gemini
AI Katkı Oranı: %26-50
Kanıt Linki: https://github.com/0zpinar/BitirmeTezi/commit/005a5f53d5895173a1d3b02c9dcbd17bd4ac095d

## Amaç
Proje raporunun Bölüm 1.2 (Soru 2), Bölüm 3.2 (Denklem 1–2) ve Bölüm 5.1 Adım 4 (Hafta 4 MVP) kapsamında; yaprağın kameradan uzaklaşması (`dz_Lag`) veya `15°` dikleşmesi/eğilmesi (`cos theta`) nedeniyle klasik 2B sistemlerin düştüğü "sahte küçülme" yanılsamasını kanıtlayan `T-VER-01-4D` doğrulama paketini geliştirmek ve gerçek KOMATSUNA `5` bitki x `10` gün (`300` RGB-D kare, `dt = 4 sa`) serisini uçtan uca koşturarak perspektif düzeltmeli sirkadiyen büyüme dalgası grafiğini üretmek.

## Yapılacaklar
- `src/verification/scene_flow_4d.py` içinde iğne-deliği (pinhole) kamera geometrisiyle metrik `[mm]` uzayda `fit_leaf_plane_ransac`, akış takipli `compute_lagrangian_delta_z`, 4B düzeltmeli `compute_4d_kinematics_step` ve sentetik `generate_synthetic_4d_rgbd_pair` fonksiyonlarını kodlamak
- `scripts/evaluate_week4_4d_komatsuna.py` aracını yazarak 3 farklı `T-VER-01-4D` senaryosunu (saf sarkma, `15°` eğilme, birleşik sarkma+eğilme) ve gerçek KOMATSUNA 10 günlük (`300` kare) 4B zaman serisini koşturmak
- 24 saatlik (`K = 6 x 4 sa`) eş-faz net büyüme eğrisini ve `A_sirk(t)` sirkadiyen salınım genliğini içeren CSV/JSON çıktıları ile `komatsuna_circadian_wave.png` grafiğini üretmek
- Sinan Kabak'ın `M03` kinematik PR'ını (`#1`) inceleyip birleştirerek tüm depoda `24/24` `pytest` uyumunu doğrulamak

## Nasıl Yapıldı
Sabit `(x, y)` noktasındaki Eulerian derinlik farkı yaprak kenarı hareket ettiğinde arka plan derinliğiyle karıştığı için, optik akışla taşınan materyal noktanın `Z_{t+1}(x + dx, y + dy) - Z_t(x, y)` Lagrangian derinlik farkı metrik `RANSAC` yaprak düzlemi üzerinden hesaplandı. Pinhole perspektif ölçek telafisi `+2 * dz_Lag / (z0 * dt)` ve eğim izdüşüm telafisi `-Delta(ln cos(theta)) / dt` terimleri 2B WLS diverjansına eklendi. Gerçek yaprak dokularıyla üretilen `T-VER-01-4D` testlerinde `%5` gerçek büyüme varken yaprak sarkıp `12°–15°` eğildiğinde 2B diverjansın `-%1.07` (sahte küçülme, `%121.68` hata) ölçtüğü; 4B düzeltmenin ise gerçek büyümeyi `%1.40 – %1.89` bağıl hata (`<= %5.0` kabul eşiği) ile kurtardığı doğrulandı. Ardından gerçek KOMATSUNA `5` bitki serisi (`266` geçerli 4-saatlik adım) koşturularak 10 günlük sirkadiyen büyüme dalgası grafiği çıkarıldı.

## AI Kullanımı
Kullanıldı mı: Evet
Hangi araç: Gemini
Ne için kullanıldı: Pinhole kamera modelinde metrik RANSAC düzlem uydurma, Lagrangian `dz` hesabı ve OpenCV tabanlı 10 günlük sirkadiyen grafik çiziminin nasıl yapılacağının sorulması.
Neden kullanıldı: Piksel koordinatlarından milimetre uzayına (`X_mm, Y_mm`) geçişte birim uyumsuzluğu yapmamak ve harici çizim kütüphanesi bağımlılığı eklemeden doğrudan PNG grafik üretmek için.
AI'ın verdiği sonucu nasıl kontrol ettiniz, neyini değiştirdiniz: Gemini'ye 4B sahne akışı denklemlerinin ve RANSAC düzlem uydurmasının nasıl kodlanacağını sordum; attığı kodları satır satır inceleyip fiziğini ve matematiğini anlayarak kendi kod tabanıma kendim yazdım. Kodlarken iki önemli noktayı düzelttim: (1) Yaprak düzlemi eğimi `cos(theta)` doğrudan piksel `(x, y)` koordinatlarıyla hesaplanırsa `mm/px` ölçeği yüzünden eğim açısı yanlış çıkıyordu; koordinatları önce `(x - cx) * z0 / f_px` ile milimetreye çevirerek `15.0°` gerçek eğimin `< 1.5°` hassasiyetle bulunmasını sağladım, (2) akış hesabı öncesinde durağan arka planın yaprak kenarındaki hızı sıfıra çekmemesi için yumuşak ROI ön-izolasyonu (`ADR-01`) uyguladım.
Ayrıntılı kayıt: (AI Kullanım Kaydı listesindeki "[AI] Hafta 4 - Gemini - ADR-03 Derinlik Çıpalama ve 4B KOMATSUNA Zaman Serisi" kartının linki)

## Sonuç ve Kanıt
- Kod dosyaları: `src/verification/scene_flow_4d.py`, `scripts/evaluate_week4_4d_komatsuna.py`, `tests/test_t_ver_01_simulator.py`
- Rapor ve grafik çıktıları: `outputs/week4_4d_komatsuna/komatsuna_4d_timeseries_report.json`, `komatsuna_10day_circadian_series.csv` (`266` geçerli adım), `komatsuna_circadian_wave.png` (karta görsel ek olarak yüklendi)
- Birim ve entegrasyon testleri: `.\.venv\Scripts\pytest.exe` -> `24 passed` (`M01` + `M03` + `T-VER-01-4D`).
```

---

## 2. `AI Kullanım Kaydı` Listesine Açılacak Ayrı AI Kartı (Hafta 4 — Bölüm 7)

- **Kart Başlığı:** `[AI] Hafta 4 - Gemini - ADR-03 Derinlik Çıpalama ve 4B KOMATSUNA Zaman Serisi`
- **Etiketler:** `AI: Kod`, `AI: Araştırma`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kim kullandı
Ahmed Taha Özpınar

## Hangi iş için
- [Geliştirme] M01 ADR-03 arka plan derinlik çıpalama, z0 kalibrasyonu ve 10-günlük şeffaf zaman serisi yürütücüsü
- [Test] 4B (RGB-D) Lagrangian dz + RANSAC yaprak düzlemi doğrulaması (T-VER-01-4D) ve 10-günlük KOMATSUNA sirkadiyen büyüme serisi

## Hangi araç
Gemini

## Neden AI kullandınız
4. hafta hedefi olan 4B (RGB-D) sahne akışında metrik RANSAC yaprak düzlemi uydurma, Lagrangian derinlik farkı (`dz_Lag`), `ADR-03` arka plan derinlik çıpalama (`Z* = s*Z + d`) ve 10 günlük sirkadiyen büyüme serisi hesaplarının nasıl yapılacağını öğrenmek, örnek kod yapılarını görüp mantığını kavrayarak kendi modüler mimarimize kodlamak için kullandım.

## AI'a ne sordunuz
1. Monoküler veya ölçek kaymalı derinlik haritalarında durağan arka plan piksellerini referans alarak `Z*_{t+1} = s * Z_{t+1} + d` En Küçük Kareler çıpalamasının aykırı sensör gürültüsüne dayanıklı şekilde nasıl yapılacağı.
2. Kinect RGB-D derinlik haritalarında metrik RANSAC düzlemi (`cos theta`), optik akış takipli Lagrangian `dz_Lag` ve perspektif/eğim düzeltmeli gerçek büyüme hızı (`div V_gercek`) ile `T-VER-01-4D` sentetik testinin nasıl kodlanacağı.

## AI ne cevap verdi
Arka plan maskesi üzerinde doğrusal regresyonla ölçek/ofset çözümü, 3 noktalı RANSAC düzlem uydurma döngüsü, iğne-deliği kamera perspektif ölçekleme formülleri ve OpenCV `polylines` ile zaman serisi çizim yapısını içeren örnek kodlar gönderdi.

## Cevabı nasıl kullandınız
- Gemini'ye her özelliğin nasıl yapılacağını sordum; gönderdiği kodları doğrudan kopyala-yapıştır yapmadım, her satırın matematiksel ve algoritmik işlevini anlayarak kendi ellerimle projeye kodladım.
- Anlayarak kodlama sürecinde şu eksikleri ve uç durumları bizzat yakalayıp düzelttim:
  1. `fit_leaf_plane_ransac` içinde düzlem denklemi ham piksel `(x, y)` ile kurulursa eğim birimi bozulduğu için pikselleri iğne-deliği kamera modeliyle (`(x - cx) * z0 / f_px`) milimetre uzayına çevirerek boyutsuz gerçek eğimi (`cos theta`) hesapladım.
  2. `anchor_relative_depth_to_background` içinde uçuşan sensör piksellerinin En Küçük Kareler eğimini bozmaması için merkezlenmiş koordinatlarda 3 adımlı iteratif `MAD` budaması ekledim.
  3. `M01Preprocessor` içinde kamera titremesi hizalaması (`R05`) çalıştığında derinlik haritasının da aynı dönüşümle hizalanmasını, ancak `Z <= 0` deliklerinin bulanmaması için `cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP` bayrağıyla taşınmasını sağladım ve `ORB` yedek matris yönünü `invertAffineTransform` ile eşitledim.

## Doğru olduğunu nasıl kontrol ettiniz
1. `T-VER-01-4D` sentetik perspektif/eğim testinde yaprak `%5` büyürken aynı anda `10–14 mm` aşağı sarkıp `12°–15°` eğildiğinde 2B ölçümün `%70 – %121` hata ile sahte küçülme verdiğini, kodladığım 4B düzeltmenin ise hatayı `%1.40 – %1.89` (`<= %5.0`) seviyesine indirdiğini doğruladım.
2. `ADR-03` testinde yapay `1.35x` ölçek + `+42 mm` kayma eklenmiş derinlik haritasında arka plan `RMSE` hatasının `243.23 mm`'den `1.68 mm`'ye düştüğünü kontrol ettim.
3. Gerçek KOMATSUNA `5` bitki (`300` RGB-D kare) serisini koşturup üretilen CSV ve PNG grafik çıktısını inceledim; ayrıca Sinan'ın `M03` PR'ı dahil `.\.venv\Scripts\pytest.exe` ile `24/24` testin geçtiğini doğruladım.

## Ne öğrendiniz
- Üstten bakan bir kamerada yaprağın sadece `12–15 mm` aşağı sarkması veya `15°` eğilmesinin görünür 2B alanı gerçek hücresel büyümeden daha fazla daraltarak sahte negatif büyüme ürettiğini; bunu düzeltmek için sabit piksel farkı (Eulerian) yerine akışla takip edilen materyal noktanın Lagrangian derinlik farkı (`dz_Lag`) ve metrik düzlem eğiminin (`cos theta`) şart olduğunu uygulamalı olarak öğrendim.
```

---

## 3. `Haftalık Raporlar` Listesi İçin Hafta 4 Raporu Taslağı (Bölüm 8)

- **Kart Başlığı:** `Hafta 4 Raporu (GG.AA - GG.AA)` *(Akademik takvim tarih aralığını yazın)*

```markdown
## Bu hafta ne yaptık
Projenin 4. hafta kilometre taşı olan 4B (`RGB-D`) Lagrangian sahne akışı, metrik `RANSAC` yaprak düzlemi eğimi (`cos theta`) ve `ADR-03` arka plan derinlik çıpalaması tamamlanarak gerçek KOMATSUNA `10` günlük (`5` bitki, `300` RGB-D kare, `266` geçerli 4-saatlik adım) sirkadiyen büyüme dalgası grafiği çıkarıldı. Ayrıca Sinan Kabak'ın `M03` kinematik türev operatörleri PR incelemesiyle `main` dalına birleştirildi ve tüm depoda `24` otomatik birim/doğrulama testi (`T-VER-01-4D` dahil) başarıyla geçirildi.

## Kim ne yaptı
| Üye | Yaptığı işler (kart linkleri) | Saat | AI kullandı mı |
|---|---|---|---|
| Ahmed Taha Özpınar | M01 ADR-03 arka plan derinlik çıpalama & z0 kalibrasyonu, 4B Lagrangian dz + RANSAC düzlem doğrulaması (T-VER-01-4D), gerçek KOMATSUNA 10-günlük sirkadiyen büyüme serisi ve M03 PR incelemesi | 11 | Evet (Gemini) |
| Sinan Kabak | M03 diverjans ve curl kinematik operatörleri ile 8 birim testi (PR #1) + (Sinan'ın diğer Hafta 4 kartlarını ekleyin) | - | Evet |
| Ahmet Eren Aktaş | (Ahmet Eren'in Hafta 4 kart linklerini ve saatini buraya ekleyin) | - | - |

## Planlayıp yapamadıklarımız ve nedeni
`M02` somut optik akış sınıflarının (`src/m02/`) `main` dalına nihai birleştirmesi devam ettiği için, 4. hafta KOMATSUNA 10 günlük 4B serisi `OpticalFlowEngineBase` sözleşmesine tam uyumlu referans 4B akış motoru üzerinden koşturularak doğrulandı; `M02` PR birleştirmesi 5. hafta MVP entegrasyonunun ilk adımı olarak yapılacak.

## Karşılaştığımız sorunlar ve çözümleri
1. Yaprak aşağı sarktığında veya `15°` eğildiğinde 2B diverjansın sahte negatif küçülme (`%121.68` hata) üretmesi -> Metrik `RANSAC` düzlemi ve Lagrangian `dz_Lag` terimleri eklenerek bağıl hata `%1.40 – %1.89` (`<= %5.0`) düzeyine indirildi.
2. Derinlik haritasında kamera hizalaması (`R05`) sırasında `Z <= 0` deliklerinin kenarlara bulanma riski -> Derinlik kanalı `INTER_NEAREST | WARP_INVERSE_MAP` ile hizalandı ve `ADR-03` arka plan çıpalamasına iteratif `MAD` aykırı değer filtresi eklendi (`RMSE: 243.23 mm -> 1.68 mm`).
3. KOMATSUNA ilk çimlenme karelerinde yaprak alanının `< %1` olması -> `run_m01_timeseries` içinde çökme olmadan `SkippedStepRecord` ile şeffaf biçimde raporlandı.

## Bu haftaki AI kullanımı
`ADR-03` derinlik çıpalama, metrik `RANSAC` yaprak düzlemi ve 4B perspektif/eğim telafisi yöntemlerinin nasıl uygulanacağı Gemini'ye soruldu; gönderilen örnek kodlar doğrudan yapıştırılmayıp mantığı anlaşılarak projeye kodlandı ve birim dönüşümü / `INTER_NEAREST` derinlik hizalama kontrolleri bizzat eklendi.

## Gelecek hafta ne yapacağız
- **Hafta 5 (Ara Savunma MVP):** `M01 -> M02 -> M03 -> M04` modüllerini tek komutla uçtan uca koşturup gerçek bitki serisinden perspektif düzeltmeli diverjans ısı haritası, örtüşmeyen üst yapraklarda poligonal Green teoremi sınır akısı (`>= %95` uyum) ve `24` saatlik eş-faz sirkadiyen büyüme eğrisini üreten çalışan MVP boru hattı ve Ara Savunma Raporu tamamlanacak.
```

---

## 4. Hafta 4 İş Kartlarını Ayrı Ayrı Pushlamak İçin Komutlar

Trello'da Hafta 4'ün iki iş kartını açtıktan sonra URL sonundaki kart numaralarını (`#<KART_NO>`, ör. `#9` ve `#10`) yazarak aşağıdaki komutlarla ayrı ayrı commit ve push yapabilirsiniz:

```powershell
# --- HAFTA 4 / İŞ KARTI 1 PUSH ---
git add src/m01/__init__.py src/m01/depth_anchoring.py src/m01/preprocessing.py src/m01/tray_cropper.py tests/test_m01_pipeline.py
git commit -m "[AI] #9 M01 ADR-03 arka plan derinlik cipalama, z0 kalibrasyonu ve zaman serisi yurutucusu eklendi"
git push origin main
Write-Output "Hafta 4 Kart 1 Kanit Linki: https://github.com/0zpinar/BitirmeTezi/commit/$(git rev-parse HEAD)"

# --- HAFTA 4 / İŞ KARTI 2 PUSH ---
git add src/verification/__init__.py src/verification/scene_flow_4d.py scripts/evaluate_week4_4d_komatsuna.py tests/test_t_ver_01_simulator.py docs/Hafta3_Mimari_ve_ADR_Kararlari.md docs/Trello_Hafta4_Kartlari_AhmedTahaOzpinar.md README.md
git commit -m "[AI] #10 4B Lagrangian dz, RANSAC yaprak duzlemi (T-VER-01-4D) ve 10 gunluk KOMATSUNA sirkadiyen serisi eklendi"
git push origin main
Write-Output "Hafta 4 Kart 2 Kanit Linki: https://github.com/0zpinar/BitirmeTezi/commit/$(git rev-parse HEAD)"
```
