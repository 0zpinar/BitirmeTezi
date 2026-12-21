# Trello Hafta 7 İş Kartları, AI Kullanım Kaydı ve Haftalık Rapor — Ahmed Taha Özpınar

> **Çalışma ve Trello Kuralları Hatırlatması:**
> 1. Kendi kartlarınızı, checklist işaretlemelerinizi ve yorumlarınızı **yalnızca kendi Trello hesabınızla (`Ahmed Taha Özpınar`)** girin.
> 2. `## Kart Bilgileri` bloğundaki satır adlarını ve sırasını **kesinlikle değiştirmeyin**.
> 3. İş bittiğinde kartı önce `İncelemede / Test` listesine taşıyın; **Ahmet Eren Aktaş** veya **Sinan Kabak** kontrol edip onay yorumu yazdıktan sonra `Tamamlandı` listesine alın. (Aynı şekilde Sinan Kabak'ın `PR #5` ve Ahmet Eren Aktaş'ın `PR #6` kartlarına da `İncelemede / Test` listesinde kod inceleme ve onay yorumu yazmayı unutmayın.)
> 4. `outputs/` klasörü `.gitignore` içinde olduğu için `outputs/week7_r06_maize/` altındaki görsel ve rapor çıktılarını (`week7_r06_overlap_and_real_ladder.png`, `week7_real_maize_droop_and_stress.png`, `week7_r06_and_maize_report.json`, `week7_maize_timeseries.csv`) **İş Kartı 2'ye doğrudan Ek (Attachment)** olarak yükleyin.
> 5. Hafta sonunda board'u **`Print, export and share -> Export as JSON`** ile dışa aktarıp `GrupNo_Hafta7.json` adıyla teslim edin.

---

## 1. Ahmed Taha Özpınar — Hafta 7 İş Kartları

### İş Kartı 1 (Hafta 7)
- **Kart Başlığı:** `[Geliştirme] M01 gerçek Zenodo 10991581 yan-görünüm mısır veri hattı: HTTP-Range panorama, NGB segmentasyonu ve R05 üst-raf hizalama`
- **Etiketler:** `Geliştirme`, `Araştırma`, `AI: Kod`, `AI: Araştırma`, `Öncelik: Yüksek`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kart Bilgileri
Hafta: 7
Sorumlu: Ahmed Taha Özpınar
Katkı Verenler: -
Tahmini Süre (saat): 6
Gerçek Süre (saat): 7
AI Kullanıldı: Evet
AI Aracı: Gemini
AI Katkı Oranı: %26-50
Kanıt Linki: https://github.com/0zpinar/BitirmeTezi/commit/<HAFTA7_COMMIT_1>

## Amaç
`plantvision.unl.edu/dataset` portalının `HTTP 404` döndürmesi nedeniyle Rapor Bölüm 2.1 Grup 3 açık arşiv stratejisi uyarınca **NC State / Zenodo `10991581` (`Maize-Drought-Stress-Dataset-Raw`, Trial 001)** gerçek yan-görünüm mısır kuraklık serisini (`4` mısır × `10` gün, `2020-10-14 .. 2020-10-23`, `Δt = 24 sa`) standart `M01` şemasına aktarmak; `NGB` (`R=NIR, G, B`) kamera modalitesine uygun ROI segmentasyonu ve `R05` üst lamba rafı alt-piksel hizalamasıyla `R04` yan-sarkma doğrulamasını gerçek veriye taşımak.

## Yapılacaklar
- `scripts/prepare_datasets.py` içine `17 GB` arşivin tamamını indirmeden `_HTTPRangeStream` ile günlük durak karelerini bellek içi okuyup faz korelasyonlu şerit panorama kuran `download_and_convert_zenodo_maize_sideview` akışını ve `Q02` kare kalite kontrolünü (alan `0.015–0.38`, ortalama parlaklık `>= 35`, uygunsuz karede `±40` komşu durak telafisi) eklemek
- `src/m01/drought_pipeline.py` içinde kırmızı kanalı `NIR` olan `NGB` kameralar için `NDVI_NGB = (NIR - B) / (NIR + B) >= 0.22` fiziksel eşikli ve üst `%12` LED lamba rafını maskeden kesen `segment_ngb_maize_roi` fonksiyonunu yazmak
- Üst sabit lamba rafından alt-piksel hizalama yapan `align_sideview_top_shelf_subpixel` (`R05`) fonksiyonunu ve `compute_sideview_leaf_droop_series(..., camera_mode="NGB", compute_optical_flow_droop=True)` akışını kodlamak
- `data/splits/maize_sideview_real_split.json` veri sızıntısız bölme manifestosunu (`test`: `maize_t01_p02_drought`, `maize_t01_p03_control`) üretmek

## Nasıl Yapıldı
`17 GB` boyutundaki Zenodo `10991581` arşivini OneDrive çalışma dizinine indirmeden `HTTP 206` parçalı okuma ile her günün en yoğun tarama oturumundan seyrek kamera durakları çekildi ve `_stitch_maize_strip_panorama_in_memory` ile bellek içinde `4` bitkiyi kapsayan yan-görünüm panoramasına dönüştürüldü. `18 Ekim` akşam oturumundaki ışık kaymasının Otsu eşiklemesini bozduğu görüldüğü için `NGB` kamerada kırmızı kanalın `NIR` taşımasından yararlanılarak sabit fiziksel `NDVI_NGB >= 0.22` eşiği kuruldu ve üst `%12` lamba rafı maskeden dışlandı. Ardından `4` mısır dizisi sabit `1:1` ölçekli pencerelere kesilerek `data/processed/maize_sideview_real/` altına yazıldı ve `maize_t01_p04` sağ kadraj taşması şeffaf sınır vakası olarak ayrılıp güvenilir merkez çift (`p02_drought` vs `p03_control`) test kümesine alındı. (Şeffaflık notu: Standart RGB `ExG` filtresi `NGB` karelerde `< %1` yeşil alan bularak `M01` fail-safe ile güvenle atladığı için `NGB` analizi doğrudan `camera_mode="NGB"` hattından yürütüldü.)

## AI Kullanımı
Kullanıldı mı: Evet
Hangi araç: Gemini
Ne için kullanıldı: `HTTP-Range` üzerinden şerit panorama birleştirme, `NGB` (`R=NIR`) spektral ayrıştırma yaklaşımı ve üst raf faz korelasyonu hizalamasının nasıl kurulacağının sorulması.
Neden kullanıldı: `17 GB` ham tarama arşivini diske indirmeden gerçek mısır verisi üzerinde `R04` ve `R05` adımlarını hızlı ve güvenilir biçimde gerçeklemek için.
AI'ın verdiği sonucu nasıl kontrol ettiniz, neyini değiştirdiniz: Nasıl yapılacağını yapay zekâya (Gemini) sordum, sohbete attığı kodları satır satır okuyup anlayarak kendim kodladım; doğrudan kopyala-yapıştır yapmadım. Kodu kendim yazarken gerçek veride ortaya çıkan üç sorunu bizzat tespit edip düzelttim: (1) `18 Ekim` akşam oturumu aydınlatma kaymasında Otsu eşiğinin arka planı seçtiğini görüp sabit `NDVI_NGB >= 0.22` ve `min_nir_intensity >= 42.0` eşiğine geçtim, (2) üstteki LED lamba rafının maskeye sızmaması için `top_shelf_cut_ratio = 0.12` kesimini ekledim, (3) tarama sırasında kadraja gölge/anomali girmesine karşı `±40` komşu durak yedeğiyle `Q02` kontrolünü ekledim.
Ayrıntılı kayıt: (AI Kullanım Kaydı listesindeki "[AI] Hafta 7 - Gemini - Gerçek Mısır NGB Veri Hattı ve R06 Örtüşme Çözümü" kartının linki)

## Sonuç ve Kanıt
- Kod ve manifesto dosyaları: `src/m01/drought_pipeline.py`, `src/m01/__init__.py`, `scripts/prepare_datasets.py`, `data/splits/maize_sideview_real_split.json`
- Doğrulama sonucu: `4` gerçek mısır dizisi (`10` gün, `dt = 24 sa`) standart şemaya aktarıldı; `test_ngb_maize_segmentation_and_top_shelf_r05_subpixel_alignment` testi geçti.
```

---

### İş Kartı 2 (Hafta 7)
- **Kart Başlığı:** `[Test] R06 yoğun örtüşme/kanopi doygunluğu B-C planı, PR #5 ve PR #6 çapraz doğrulaması ve gerçek yaprak bileşen merdiveni`
- **Etiketler:** `Test`, `Geliştirme`, `Dokümantasyon`, `AI: Kod`, `AI: Araştırma`, `AI: Metin`, `Öncelik: Yüksek`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kart Bilgileri
Hafta: 7
Sorumlu: Ahmed Taha Özpınar
Katkı Verenler: Ahmet Eren Aktaş (%10), Sinan Kabak (%10)
Tahmini Süre (saat): 6
Gerçek Süre (saat): 8
AI Kullanıldı: Evet
AI Aracı: Gemini
AI Katkı Oranı: %26-50
Kanıt Linki: https://github.com/0zpinar/BitirmeTezi/commit/<HAFTA7_COMMIT_2>

## Amaç
6. haftadan devreden `komatsuna_p03` geç evre kanopi doygunluğu ve `> %40` yoğun `Tip-1` yaprak örtüşmesi risklerini `R06` B-Planı (bölgesel yaprak ucu/üst lob) ve C-Planı (`IQR` budanmış medyan) ile çözmek; ayrıca `PR #5` (`Sinan Kabak`: `src/m03/stres.py`) ve `PR #6` (`Ahmet Eren Aktaş`: `src/m02/engines.py` `confidence_mode="soft"` ve bileşen merdiveni) modüllerini gerçek `Aberystwyth test`, `KOMATSUNA` ve `Zenodo 10991581` mısır verileri üzerinde çapraz doğrulamak (`F02`, `F03`, `F04`, `R06`).

## Yapılacaklar
- `src/verification/week7_r06_and_maize_validation.py` içinde `compute_r06_regional_apex_and_trimmed_kinematics` (`C^2` ağırlıklı yaprak ucu `WLS` + `IQR` ∩ `%15–%85` budanmış medyan) ve `generate_heavy_multi_leaf_occlusion_pair` fonksiyonlarını kodlamak
- Yoğun `Tip-1` örtüşmede (`8` çift, `Aberystwyth test`, `seed=42`) `PR #6` `binary` vs `soft` güven modunu ve `R06` B+C planını `Farnebäck`, `TV-L1` ve `R03 DIS` üzerinde sınamak
- `12` gerçek `Aberystwyth test` yaprağı çiftinde `4` basamaklı adil bileşen merdivenini (`Ham -> +Işık Norm -> +Parlama -> +Ön-Hizalama & B3 Tam`, `%95` Bootstrap GA) koşturmak
- `komatsuna_p03` doygun kanopi kurtarma ve gerçek `Zenodo 10991581` mısırda (`PR #5` `m03.stres`) erken alarm doğrulamalarını `scripts/evaluate_week7_r06_and_real_maize.py`, `tests/test_week7_r06_and_maize.py` ve `docs/Hafta7_R06_Kanopi_Doygunlugu_ve_Gercek_Misir_Dogrulamasi.md` ile tamamlamak

## Nasıl Yapıldı
Yoğun örtüşmede (`> %40` güvensiz alan) `TV-L1` motoru `8/8` çiftte `R06` eşiğini (%44.55 ortalama güvensiz alan) doğru tetikledi; `PR #6` `soft` güveni `binary`'ye göre hatayı düşürdü (`%29.94 -> %27.53`) ve `R06` B+C birleşimi diverjans `MAE` hatasını **`%25.11 -> %13.80` (`-%45.04`)** seviyesine indirdi. Buna karşın `Farnebäck` (`+%38.66`) ve `R03 DIS` (`+%88.66`) motorlarında aşırı zıt kaymanın güvenilir sanılan piksellere sızması nedeniyle `WLS` ve `R06` hatası yükseldi; bu sonuç gizlenmeden şeffaf biçimde raporlanıp yoğun örtüşmede `TV-L1 + R06` seçiminin teknik gerekçesi yapıldı. Gerçek `Aberystwyth test` bileşen merdiveninde tam yapılandırmalar `F02 <= 1.25 px` eşiğini geçti (`Farnebäck: 0.5106 px`, `TV-L1: 0.5765 px`, `R03 DIS: 0.2254 px`). `komatsuna_p03` kuraklık serisinde `F1` skoru `0.0625 -> 0.8158` (`+64.0 sa` erken tespit; doygun kontrolde `5` yanlış alarm şeffaf raporlandı) seviyesine çıktı. Gerçek Zenodo `10991581` mısır test çiftinde (`p02_drought` vs `p03_control`) `m03.stres` büyüme alarmı **Gün 3**, renk alarmı **Gün 9** anında gelerek **`+6 gün (+144.0 saat)`** erken tespit sağladı.

## AI Kullanımı
Kullanıldı mı: Evet
Hangi araç: Gemini
Ne için kullanıldı: `R06` bölgesel yaprak ucu/üst katman maskeleme, `IQR ∩ %15–%85` budanmış medyan birleştirme, `4` basamaklı bileşen merdiveni değerlendirmesi ve `Hafta 7` teknik rapor düzeninin nasıl kurulacağının sorulması.
Neden kullanıldı: `PR #5` ve `PR #6` ekip modüllerini gerçek veriler üzerinde tek bir adil çapraz doğrulama akışında test etmek için.
AI'ın verdiği sonucu nasıl kontrol ettiniz, neyini değiştirdiniz: Nasıl yapılacağını yapay zekâya (Gemini) sordum, sohbete attığı kodları satır satır okuyup anlayarak kendim kodladım; doğrudan kopyala-yapıştır yapmadım. Kodlama ve test aşamasında şu noktaları bizzat kontrol edip uyarladım: (1) `C^2` sürekli güven ağırlıklı `WLS` ile `IQR` budanmış medyan oranını (`0.60/0.40`, `0.65/0.35`, `0.70/0.30`) tetikleme türüne göre ayırdım, (2) `Farnebäck` ve `DIS` motorlarının yoğun zıt-yönlü örtüşmede kötüleştiğini görünce sonucu gizlemek yerine `week7_r06_and_maize_report.json` ve rapora şeffaf bulgu olarak yazdım, (3) `tests/test_week7_r06_and_maize.py` (`4/4`) ve tüm depo `pytest` (`113/113`) sonuçlarını çalıştırarak doğruladım.
Ayrıntılı kayıt: (AI Kullanım Kaydı listesindeki "[AI] Hafta 7 - Gemini - Gerçek Mısır NGB Veri Hattı ve R06 Örtüşme Çözümü" kartının linki)

## Sonuç ve Kanıt
- Kod ve dokümanlar: `src/verification/week7_r06_and_maize_validation.py`, `scripts/evaluate_week7_r06_and_real_maize.py`, `tests/test_week7_r06_and_maize.py`, `docs/Hafta7_R06_Kanopi_Doygunlugu_ve_Gercek_Misir_Dogrulamasi.md`
- Eklenen görsel ve veri kanıtları: `outputs/week7_r06_maize/week7_r06_and_maize_report.json`, `week7_r06_overlap_and_real_ladder.png`, `week7_real_maize_droop_and_stress.png`, `week7_maize_timeseries.csv`
- Test sonucu: `tests/test_week7_r06_and_maize.py` (`4/4 passed`), tüm depo `.\.venv\Scripts\pytest.exe` (`113/113 passed`).
```

---

## 2. `AI Kullanım Kaydı` Listesine Açılacak Ayrı AI Kartı (Hafta 7 — Bölüm 7)

> **Kullanıcıya Not:** Trello'ya girerken aşağıdaki `AI'a ne sordunuz` maddelerini gerçekte yazdığınız prompt metinleriyle karşılaştırıp güncelleyin ve `<BURAYA_GEMINI_PAYLASIM_LINKI>` alanına Gemini konuşmanızın paylaşım linkini ekleyin.

- **Kart Başlığı:** `[AI] Hafta 7 - Gemini - Gerçek Mısır NGB Veri Hattı ve R06 Örtüşme Çözümü`
- **Etiketler:** `AI: Kod`, `AI: Araştırma`, `AI: Metin`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kim kullandı
Ahmed Taha Özpınar

## Hangi iş için
- [Geliştirme] M01 gerçek Zenodo 10991581 yan-görünüm mısır veri hattı: HTTP-Range panorama, NGB segmentasyonu ve R05 üst-raf hizalama
- [Test] R06 yoğun örtüşme/kanopi doygunluğu B-C planı, PR #5 ve PR #6 çapraz doğrulaması ve gerçek yaprak bileşen merdiveni

## Hangi araç
Gemini

## Neden AI kullandınız
Gerçek Zenodo `10991581` NGB yan-görünüm mısır serisini diske `17 GB` indirmeden okuyup panorama/hizalama kurmanın, ayrıca `R06` yoğun yaprak örtüşmesi ve kanopi doygunluğu için bölgesel yaprak ucu (`WLS`) + budanmış medyan (`IQR`) birleşiminin nasıl yapılacağını öğrenip kendi modüllerimize kodlamak için kullandım.

## AI'a ne sordunuz
1. `NGB` (`R=NIR, G, B`) yan-görünüm mısır görüntülerinde ışık değişiminden etkilenmeden bitki ROI'si nasıl ayrılır ve üstteki sabit lamba rafı nasıl dışlanır?
2. Uzak bir `zip` arşivinden `HTTP-Range` ile yalnızca seçili `.jpg` durak kareleri bellekte nasıl okunup faz korelasyonuyla şerit panorama ve üst-raf hizalaması yapılır?
3. Yoğun örtüşmede (`> %40`) `IQR` ∩ `%15–%85` budanmış medyan ile `C^2` ağırlıklı bölgesel yaprak ucu `WLS` diverjans hesabı nasıl yazılır?
4. `PR #5` (`m03.stres`) ve `PR #6` (`m02 soft` güven) modüllerini gerçek veride sınayan çapraz doğrulama ve bileşen merdiveni nasıl kurgulanır?

Konuşma paylaşım linki: <BURAYA_GEMINI_PAYLASIM_LINKI>

## AI ne cevap verdi
`NDVI_NGB = (NIR - B) / (NIR + B)` spektral indeks formülünü, `cv2.phaseCorrelate` tabanlı şerit panorama ve alt-piksel kayma kestirimini, `R06` üst katman/yaprak ucu maskeleme ile `IQR` budanmış medyan birleşimini açıklayan yaklaşım ve örnek kod parçaları sundu.

## Cevabı nasıl kullandınız
- Nasıl yapılacağını yapay zekâya (Gemini) sordum, sohbete attığı kodları satır satır okuyup anlayarak kendim kodladım; doğrudan kopyala-yapıştır yapmadım.
- Kodu anlayarak kendim yazarken gerçek veri üzerinde şu uyarlamaları ve düzeltmeleri bizzat yaptım:
  1. `18 Ekim` akşam oturumu ışık kaymasında Otsu eşiğinin arka planı aldığını görüp sabit `NDVI_NGB >= 0.22` ve `min_nir_intensity >= 42.0` eşiğine geçtim.
  2. Üst LED lamba rafının maskeye karışmasını engellemek için `top_shelf_cut_ratio = 0.12` kesimini ekledim.
  3. Tarama karelerindeki gölge/anomali durumlarına karşı alan (`0.015–0.38`) ve parlaklık (`>= 35.0`) tabanlı `Q02` kontrolü ile `±40` komşu durak yedeğini ekledim.
  4. Yoğun örtüşme testinde `Farnebäck` ve `R03 DIS` motorlarının `R06` ile hatasının arttığını görünce sonucu gizlemeden rapora şeffafça yazdım ve `TV-L1 + R06` birleşiminin teknik gerekçesini netleştirdim.

## Doğru olduğunu nasıl kontrol ettiniz
1. `.\.venv\Scripts\python.exe scripts/evaluate_week7_r06_and_real_maize.py` çalıştırılarak `week7_r06_and_maize_report.json` ve `2` PNG grafik çıktısı üretildi (`TV-L1 R06: %25.11 -> %13.80`, gerçek mısır test çiftinde `+144.0 sa` erken alarm, `komatsuna_p03 F1: 0.0625 -> 0.8158`).
2. `tests/test_week7_r06_and_maize.py` (`4/4`) ve tüm depo `.\.venv\Scripts\pytest.exe` (`113/113`) testlerinin tamamının geçtiği doğrulandı.

## Ne öğrendiniz
- `NGB` gibi yakın kızılötesi (`NIR`) taşıyan kameralarda standart RGB `ExG` renk filtresinin işe yaramadığını ve spektral fark indeksinin (`NDVI_NGB`) aydınlatma değişimlerine Otsu'dan çok daha dayanıklı olduğunu öğrendim.
- Yoğun yaprak örtüşmesinde (`> %40`) ileri-geri akış hatasını yalnızca ikili (`binary`) eşiklemek yerine sürekli `C^2` ağırlığı ve bölgesel üst-kanopi (`R06`) seçimiyle birleştirmenin yalnızca global varyasyonel (`TV-L1`) akışta tutarlı iyileşme verdiğini deneysel olarak gördüm.
```

---

## 3. `Haftalık Raporlar` Listesi İçin Hafta 7 Raporu Taslağı (Bölüm 8)

- **Kart Başlığı:** `Hafta 7 Raporu (GG.AA - GG.AA)` *(Akademik takvim tarih aralığını yazın)*

```markdown
## Bu hafta ne yaptık
6–7. hafta kilometre taşının ikinci iterasyonu kapsamında; `plantvision.unl.edu` portalının `HTTP 404` vermesi üzerine gerçek **Zenodo `10991581`** (`Trial001`, `4` mısır × `10` gün) `NGB` yan-görünüm mısır kuraklık serisi `HTTP-Range` ile standart `M01` şemasına aktarıldı ve `PR #5` (`m03.stres`) ile `+6 gün (+144.0 sa)` erken tespit doğrulandı. Ayrıca `PR #6` (`m02 soft` güven & bileşen merdiveni) ve `R06` yoğun örtüşme / kanopi doygunluğu B-C planları gerçek `Aberystwyth test` ve `komatsuna_p03` serilerinde doğrulandı (`113/113 passed`).

## Kim ne yaptı
| Üye | Yaptığı işler (kart linkleri) | Saat | AI kullandı mı |
|---|---|---|---|
| Ahmed Taha Özpınar | Gerçek Zenodo 10991581 NGB mısır veri hattı & R05 üst-raf hizalama, R06 yoğun örtüşme/kanopi doygunluğu B-C planı ve PR #5/#6 çapraz doğrulaması | 15 | Evet (Gemini) |
| Ahmet Eren Aktaş | (Ahmet Eren'in Hafta 7 kart linklerini ve saatini buraya ekleyin) | - | - |
| Sinan Kabak | Mısır kuraklık seti Deneme 3 ve tek kare ölçümü (https://trello.com/c/1cinBq4z), M03 stres alarmı Deneme 3 kuraklık testi: kuraklık öncesi yanlış alarm tespiti ve piksel yöntemi (https://trello.com/c/dPP0wA0l), PR #9 | 5 | Evet (Claude) |

## Planlayıp yapamadıklarımız ve nedeni
1. `UNL-CPPD` (`plantvision.unl.edu/dataset`) portalı `HTTP 404` döndürdüğü için Rapor Bölüm 2.1 Grup 3 açık arşiv stratejisi gereği eşdeğer gerçek yan-görünüm mısır kuraklık serisi olan `Zenodo 10991581` verisine geçildi.
2. `RAFT` derin optik akış modeli GPU/PyTorch bulunmayan CPU geliştirme ortamında çalıştırılamadığı için `R03` B-Planı (`DIS`) ve C-Planı (`TV-L1`) ile devam edildi.

## Karşılaştığımız sorunlar ve çözümleri
1. `18 Ekim` akşam oturumunda NGB karelerinde Otsu eşiklemesinin aydınlatma kaymasıyla bozulması -> Sabit `NDVI_NGB >= 0.22` ve üst `%12` lamba rafı kesimiyle çözüldü.
2. Yoğun `Tip-1` örtüşmede `Farnebäck` ve `DIS` motorlarının `R06` altında zıt kaymayı güvenilir bölgeye sızdırması -> Şeffafça raporlandı ve yoğun örtüşmede `TV-L1 + R06` birleşimi seçildi (`MAE: %25.11 -> %13.80`).
3. `komatsuna_p03` geç evre saksı doygunluğu -> `R06` plato algılama ve üst kanopi ağırlık kaydırmasıyla `F1 = 0.0625 -> 0.8158` (`+64.0 sa`) seviyesine kurtarıldı.

## Bu haftaki AI kullanımı
`NGB` segmentasyonu, `HTTP-Range` panorama/faz korelasyonu, `R06` bölgesel `WLS` ve `IQR` budanmış medyan yöntemlerinin nasıl yapılacağı Gemini'ye soruldu; verdiği kodlar kopyalanmadan satır satır anlaşılıp gerçek veri düzeltmeleri bizzat eklenerek kodlandı.

## Gelecek hafta ne yapacağız
- **Hafta 8 (8–9. Hafta Kilometre Taşı 1. İterasyonu):** Rapor Tablo 6.2 tam kontrollü ablasyon (`EXP-0`, `ABL-1..4`), `ChronoRoot 2.0 NIR` dahil 4 uluslararası veri grubunda sıfır-ayar çapraz genelleme, `Tip-1..4` kök neden hata analizi ve `F05` etkileşimli masaüstü PC GUI uygulaması geliştirilecek.
```

---

## 4. Hafta 7 İş Kartlarını Commit ve Pushlamak İçin Komutlar

Trello'da Hafta 7'nin iki iş kartını açtıktan sonra kart URL'lerinin sonundaki kart numaralarını (`#<KART_NO>`, ör. `#15` ve `#16`) aşağıdaki komutlara yazarak sırayla çalıştırın:

```powershell
# --- HAFTA 7 / İŞ KARTI 1 PUSH ---
git add src/m01/drought_pipeline.py src/m01/__init__.py scripts/prepare_datasets.py data/splits/maize_sideview_real_split.json
git commit -m "[AI] #15 Gercek Zenodo 10991581 misir NGB veri hatti ve R05 ust-raf hizalama eklendi"
git push origin main
Write-Output "Hafta 7 Kart 1 Kanit Linki: https://github.com/0zpinar/BitirmeTezi/commit/$(git rev-parse HEAD)"

# --- HAFTA 7 / İŞ KARTI 2 PUSH ---
git add src/verification/week7_r06_and_maize_validation.py scripts/evaluate_week7_r06_and_real_maize.py tests/test_week7_r06_and_maize.py docs/Hafta7_R06_Kanopi_Doygunlugu_ve_Gercek_Misir_Dogrulamasi.md docs/Trello_Hafta7_Kartlari_AhmedTahaOzpinar.md
git commit -m "[AI] #16 R06 yogun ortusme B-C plani, PR #5/#6 capraz dogrulama ve gercek yaprak bilesen merdiveni eklendi"
git push origin main
Write-Output "Hafta 7 Kart 2 Kanit Linki: https://github.com/0zpinar/BitirmeTezi/commit/$(git rev-parse HEAD)"
```
