# Trello Hafta 6 İş Kartları, AI Kullanım Kaydı ve Haftalık Rapor — Ahmed Taha Özpınar

> **Çalışma ve Trello Kuralları Hatırlatması:**
> 1. Kendi kartlarınızı, checklist işaretlemelerinizi ve yorumlarınızı **yalnızca kendi Trello hesabınızla (`Ahmed Taha Özpınar`)** girin.
> 2. `## Kart Bilgileri` bloğundaki satır adlarını ve sırasını **kesinlikle değiştirmeyin**.
> 3. İş bittiğinde kartı önce `İncelemede / Test` listesine taşıyın; **Ahmet Eren Aktaş** veya **Sinan Kabak** kontrol edip onay yorumu yazdıktan sonra `Tamamlandı` listesine alın.
> 4. `outputs/` klasörü `.gitignore` içinde olduğu için `outputs/week6_r03_drought/` altındaki 2 görsel çıktıyı (`week6_method_a_vs_b_r03_comparison.png`, `week6_drought_leadtime_and_sideview.png`) ve `week6_r03_and_drought_report.json` dosyasını **İş Kartı 2'ye doğrudan Ek (Attachment)** olarak yükleyin.
> 5. Hafta sonunda board'u **`Print, export and share -> Export as JSON`** ile dışa aktarıp `GrupNo_Hafta6.json` adıyla teslim edin.

---

## 1. Ahmed Taha Özpınar — Hafta 6 İş Kartları

### İş Kartı 1 (Hafta 6)
- **Kart Başlığı:** `[Geliştirme] M01 kuraklık veri hattı: OPPD Zenodo HTTP-Range indirici, 1:1 sabit ölçekli tuval, ExG/L*a*b* kloroz referansı ve yan görünüm sarkma analizörü`
- **Etiketler:** `Geliştirme`, `AI: Kod`, `AI: Araştırma`, `Öncelik: Yüksek`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kart Bilgileri
Hafta: 6
Sorumlu: Ahmed Taha Özpınar
Katkı Verenler: -
Tahmini Süre (saat): 5
Gerçek Süre (saat): 6
AI Kullanıldı: Evet
AI Aracı: Gemini
AI Katkı Oranı: %26-50
Kanıt Linki: https://github.com/0zpinar/BitirmeTezi/commit/59bd1de4d090e1ce7a383dbb05c0180ba4d8a479

## Amaç
Proje raporunun Bölüm 2.1 Grup 3 (`OPPD` kuraklık serileri, kontrollü turgor sönümleme testi ve `UNL-CPPD` yan görünüm), Bölüm 3.1 (`F04`), Bölüm 7 (`R04` C-Planı) ve Bölüm 8.2 (6–7. Hafta kilometre taşı) kapsamında; `F04` erken stres doğrulamasının ihtiyaç duyduğu kuraklık verilerini `M01` standart şemasına aktarmak ve kinematik stres skoruyla karşılaştırılacak klasik renk/kloroz referansını üretmek.

## Yapılacaklar
- `scripts/prepare_datasets.py` içine Zenodo `7501825` (`OPPD`) arşivini tamamını indirmeden yalnızca gereken dosyaları çeken `_HTTPRangeStream` (`HTTP-Range` ile okunabilir zip akışı) sınıfını ve gerçek `G1 (Ideal)` / `G2 (Drought)` `track_id` zaman serisi dönüştürücüsünü eklemek
- `src/m01/drought_pipeline.py` içinde değişken boyutlu `OPPD` kırpımlarını yeniden boyutlandırmadan sabit toprak tuvaline gömen `embed_variable_crops_on_fixed_canvas` fonksiyonunu yazmak
- Yaprak ROI içinde `ExG`, `GRVI` ve `CIE L*a*b*` kloroz indekslerini çıkaran `extract_colorimetric_frame` / `extract_sequence_color_series` ve ilk `48 sa` referans periyoduna göre sızıntısız z-skor üreten `standardize_chlorosis_series` fonksiyonlarını yazmak
- Gerçek `KOMATSUNA` RGB-D serileri üzerine bilinen `t0` anında turgor kaybı + büyüme frenlemesi + sarkma ve gecikmeli kloroz uygulayan `generate_controlled_turgor_chlorosis_sequence` üretecini yazmak
- `0°` ve `90°` yan görünüm serilerinde yaprak ucu dikey sarkma hızını (`v_yan = dy_tip / dt`) ölçen `compute_sideview_leaf_droop_series` fonksiyonunu yazmak ve `OPPD` için sızıntısız `%60/%20/%20` Plant-ID bölmesini (`data/splits/oppd_real_tracks_split.json`) üretmek

## Nasıl Yapıldı
`OPPD` arşivi çok büyük olduğu için önce tamamını indirmeyi denemek yerine Python `io.RawIOBase` tabanlı bir `HTTP-Range` akışı kurularak `zipfile` modülünün yalnızca ilgili `G1/G2` bitki dosyalarını okuması sağlandı; böylece `10` gerçek bitki dizisi OneDrive klasörünü şişirmeden standart şemaya aktarıldı. İlk denemede `OPPD` kırpımları `cv2.resize` ile ortak boyuta getirildiğinde bitkinin günden güne büyümesinin görüntüde tamamen yok olduğu (diverjansın sıfıra yaklaştığı) görüldü; bu yüzden kırpımlar `1:1` fiziksel ölçek korunarak sabit bir toprak tuvalinin merkezine gömüldü. Kloroz referansında yalnızca `CIE b*` değerini artırmanın `ExG = 2G - R - B` indeksini yanlışlıkla yükselttiği fark edildi; gerçek klorofil kaybını temsil etmek için kırmızı kanal soğurma kaybı (`R -> 0.90*G`) modellendi ve sınır piksellerinin renk ortalamasını bozmaması için `ADR-01` uyarınca `2 px` iç erozyon uygulandı. `G1` ve `G2` gruplarının farklı sera denemelerinden geldiği görüldüğü için gruplar arası mutlak karşılaştırma yerine bitki içi zaman serisi eğilimi raporlandı.

## AI Kullanımı
Kullanıldı mı: Evet
Hangi araç: Gemini
Ne için kullanıldı: Zenodo'daki büyük zip arşivinden `HTTP-Range` ile yalnızca gerekli dosyaların nasıl okunacağının, `ExG / GRVI / CIE L*a*b*` kloroz indekslerinin nasıl hesaplanacağının ve değişken boyutlu kırpımların ölçek bozulmadan tuvale nasıl gömüleceğinin sorulması.
Neden kullanıldı: Gigabaytlarca veriyi indirmeden gerçek `OPPD` serilerine erişmek ve `F04` için doğru bir renk/kloroz kıyas referansı kurmak için.
AI'ın verdiği sonucu nasıl kontrol ettiniz, neyini değiştirdiniz: Yapay zekâya kodu nasıl yapacağımı sordum; verdiği örnek kodları kopyala-yapıştır yapmadan satır satır okuyup mantığını anlayarak kendi modülüme kendim kodladım. Kendim kodlarken şu noktaları fark edip düzelttim: (1) `cv2.resize` ile boyut eşitlemenin büyüme sinyalini sildiğini görüp `1:1` sabit tuvale gömmeye geçtim, (2) yalnızca `b*` artışının `ExG`'yi yapay yükselttiğini görüp kırmızı kanal kaybını ve `2 px` iç erozyonu ekledim, (3) `G1/G2` farklı denemelerden geldiği için gruplar arası değil bitki içi eğilim raporladım.
Ayrıntılı kayıt: (AI Kullanım Kaydı listesindeki "[AI] Hafta 6 - Gemini - Alternatif Optik Akış (R03), OPPD Kuraklık Veri Hattı ve F04 Erken Stres Doğrulaması" kartının linki)

## Sonuç ve Kanıt
- Kod dosyaları: `src/m01/drought_pipeline.py`, `src/m01/__init__.py`, `scripts/prepare_datasets.py`, `data/splits/oppd_real_tracks_split.json`
- Doğrulama sonucu: `10` gerçek `OPPD` dizisi (`5` Ideal + `5` Drought, $\Delta t \approx 24$ sa) standart şemaya aktarıldı ve `--verify` ile doğrulandı; `test_oppd_variable_crop_fixed_canvas_embedding_preserves_physical_growth` testi `1:1` tuvalin fiziksel büyümeyi koruduğunu gösterdi.
```

---

### İş Kartı 2 (Hafta 6)
- **Kart Başlığı:** `[Geliştirme] Yöntem A (TV-L1) vs Yöntem B / R03 (DIS & Çok-Ölçekli TV-L1) adil karşılaştırması, B3 örtüşme maskesi ve F04 çift-modlu erken stres doğrulaması`
- **Etiketler:** `Geliştirme`, `Test`, `Dokümantasyon`, `AI: Kod`, `AI: Araştırma`, `AI: Metin`, `Öncelik: Yüksek`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kart Bilgileri
Hafta: 6
Sorumlu: Ahmed Taha Özpınar
Katkı Verenler: Ahmet Eren Aktaş (%15)
Tahmini Süre (saat): 7
Gerçek Süre (saat): 8
AI Kullanıldı: Evet
AI Aracı: Gemini
AI Katkı Oranı: %26-50
Kanıt Linki: https://github.com/0zpinar/BitirmeTezi/commit/67a2d7a536255779e816be639c578c0ac854dc14

## Amaç
Proje raporunun Bölüm 8.2 (6–7. Hafta: Alternatif Yöntem ve Çift-Modlu Stres Modülü), Bölüm 6.1–6.3 (adil deney ve `B3` örtüşme analizi), Bölüm 7 (`R03`) ve Bölüm 3.1 (`F04`) kapsamında; danışman kontrol sorusuna (*"Yöntem A ve Yöntem B karşılaştırması aynı veri ve donanımda adil yürütülüyor mu?"*) somut kanıt üretmek ve kinematik stres skorunun renk sararmasından `>= 24 saat` önce, `F1 >= 0.88` ile alarm verdiğini doğrulamak.

## Yapılacaklar
- `src/verification/week6_method_b_r03.py` içinde PyTorch/torchvision varsa `raft_small` modelini çalıştıran `OptionalRAFTM02Engine`, yoksa `R03` B-Planı `R03DisOpticalFlowEngine` (DIS + varyasyonel iyileştirme) ve C-Planı `R03MultiScaleTVL1Engine` (yapı-doku ayrıştırmalı `3` farklı `λ` varyantı) motorlarını `OpticalFlowEngineBase` sözleşmesiyle yazmak
- İleri-geri akış tutarlılığından güven haritası üreten `compute_forward_backward_confidence` (`B3`, `||df + db||_2 <= tau_occ`) ve yaprak örtüşmesi test çifti üreten `generate_self_occlusion_pair` fonksiyonlarını yazmak
- Yalnızca ayrılmış `test` bölmesinde, `seed=42` ve `1000` örneklemeli `%95 Bootstrap GA` (`compute_bootstrap_ci_95`) ile tüm motorları kıyaslayan `evaluate_fair_flow_models` fonksiyonunu ve `dt`'ye göre otomatik `γ = 0` makro moda geçen `evaluate_dual_mode_drought_pair` fonksiyonunu yazmak
- `scripts/evaluate_week6_raft_r03_and_drought.py` tek komutlu koşucusunu, `tests/test_week6_r03_and_drought.py` testlerini ve `docs/Hafta6_Alternatif_Akis_R03_ve_Kuraklik_Stres_Hatti.md` raporunu hazırlamak; `scripts/evaluate_m02_verification.py` içine `--include-r03-dis` bayrağını eklemek

## Nasıl Yapıldı
Önce `OptionalRAFTM02Engine.check_availability()` ile ortam denetlendi; geliştirme ortamı GPU ve PyTorch içermeyen CPU sanal ortamı (`Python 3.14`) olduğu için Rapor Bölüm 7 `R03` uyarınca B-Planı (`DIS`) ve C-Planı (çok-ölçekli `TV-L1`) devreye alındı ve bu karar rapora şeffafça yazıldı. Karşılaştırmanın adil olması için tüm motorlar aynı `21` gerçek Aberystwyth `test` yaprağında, aynı `M01` ön-işlemesiyle, aynı donanımda ve sabit `seed=42` ile koşturuldu; sonuçlar `%95` bootstrap güven aralıklarıyla ve `4` zorluk dilimiyle (saf büyüme, eğilme+gama, `Tip-3` sıçrama, `Tip-1` örtüşme) raporlandı. `DIS` motoru `TV-L1`'e göre `2.37x` daha hızlı (`0.571 sn` vs `1.356 sn`) ve `MAE = %1.72` verdi; C-Planı `λ = 0.35` varyantı `B3` maskesiyle `Tip-1` örtüşme hatasını `%43.3` azaltarak `%1.10`'a indirdi. Kuraklık doğrulamasında gerçek `KOMATSUNA` serisine `t0 = 112 sa`'de sulama kesimi uygulandı; eşzamanlı sağlıklı kontrol bitkisine göre boyutsuzlaştırılmış `Φ_stres` skoru ($\Phi_{alarm} = 1.65$, $p < 0.001$) `ExG / L*a*b*` z-skoruyla kıyaslandı. `dev` bölmesindeki `komatsuna_p03` örneğinde kontrol bitkisinin saksı sınırına ulaşıp büyümesinin durması nedeniyle alarm üretilemedi; bu durum gizlenmeden sınır analizi olarak rapora yazıldı ve 7. hafta için `R06` B-Planı hazırlandı.

## AI Kullanımı
Kullanıldı mı: Evet
Hangi araç: Gemini
Ne için kullanıldı: `DIS Optical Flow` ve yapı-doku ayrıştırmalı `TV-L1` motorlarının nasıl kurulacağının, ileri-geri akış tutarlılık maskesinin (`B3`) ve bootstrap güven aralığının nasıl hesaplanacağının sorulması ile Hafta 6 rapor şablon düzeni.
Neden kullanıldı: GPU/PyTorch olmayan ortamda `R03` alternatif yöntemini doğru kurmak ve Yöntem A / Yöntem B karşılaştırmasını istatistiksel olarak adil yapmak için.
AI'ın verdiği sonucu nasıl kontrol ettiniz, neyini değiştirdiniz: Yapay zekâya bu kodları nasıl yapacağımı sordum; verdiği kodları doğrudan yapıştırmadım, her adımı okuyup mantığını anlayarak kendim kodladım. Kendim yazarken şu noktaları fark edip düzelttim: (1) `B3` eşiğini sabit piksel değeri yerine hız büyüklüğüyle ölçeklenen `tau_occ = 0.55 + 0.06 * |V|` olarak kurdum, çünkü sabit eşik hızlı sıçramalarda doğru vektörleri de eliyordu, (2) adil karşılaştırma için değerlendirmeyi yalnızca ayrılmış `test` bölmesiyle sınırladım ve tüm motorlarda aynı `seed=42`'yi kullandım, (3) `Φ_stres` alarm eşiğini rastgele seçmek yerine analitik `p < 0.001` eşiğine (`1.65`) ve eşzamanlı sağlıklı kontrol referansına bağladım.
Ayrıntılı kayıt: (AI Kullanım Kaydı listesindeki "[AI] Hafta 6 - Gemini - Alternatif Optik Akış (R03), OPPD Kuraklık Veri Hattı ve F04 Erken Stres Doğrulaması" kartının linki)

## Sonuç ve Kanıt
- Kod ve dokümanlar: `src/verification/week6_method_b_r03.py`, `src/verification/__init__.py`, `scripts/evaluate_week6_raft_r03_and_drought.py`, `scripts/evaluate_m02_verification.py`, `tests/test_week6_r03_and_drought.py`, `docs/Hafta6_Alternatif_Akis_R03_ve_Kuraklik_Stres_Hatti.md`, `README.md`
- Üretilen kanıtlar (karta Ek olarak yüklendi): `outputs/week6_r03_drought/week6_r03_and_drought_report.json`, `week6_method_a_vs_b_r03_comparison.png`, `week6_drought_leadtime_and_sideview.png`, `week6_drought_timeseries.csv`
- Doğrulama sonucu: `KOMATSUNA test` serisinde `+56.0 sa` erken tespit (`F1 = 0.9508`), `val` serisinde `+104.0 sa` erken tespit (`F1 = 0.9667`), kontrol bitkilerinde `0` yanlış alarm; `UNL-CPPD` formatındaki kontrollü sentetik yan görünüm serisinde `+72.0 sa` erken uyarı.
- Otomatik test paketi: `.\.venv\Scripts\pytest.exe` -> `62/62 passed` (`%100`).
```

---

## 2. `AI Kullanım Kaydı` Listesine Açılacak Ayrı AI Kartı (Hafta 6 — Bölüm 7)

- **Kart Başlığı:** `[AI] Hafta 6 - Gemini - Alternatif Optik Akış (R03), OPPD Kuraklık Veri Hattı ve F04 Erken Stres Doğrulaması`
- **Etiketler:** `AI: Kod`, `AI: Araştırma`, `AI: Metin`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kim kullandı
Ahmed Taha Özpınar

## Hangi iş için
- [Geliştirme] M01 kuraklık veri hattı: OPPD Zenodo HTTP-Range indirici, 1:1 sabit ölçekli tuval, ExG/L*a*b* kloroz referansı ve yan görünüm sarkma analizörü
- [Geliştirme] Yöntem A (TV-L1) vs Yöntem B / R03 (DIS & Çok-Ölçekli TV-L1) adil karşılaştırması, B3 örtüşme maskesi ve F04 çift-modlu erken stres doğrulaması

## Hangi araç
Gemini

## Neden AI kullandınız
6. hafta kapsamında GPU/PyTorch olmayan ortamda alternatif optik akış yönteminin (`R03` DIS ve çok-ölçekli `TV-L1`) nasıl kurulacağını, büyük Zenodo arşivinden yalnızca gerekli dosyaların nasıl okunacağını, kloroz indekslerinin ve bootstrap güven aralığının nasıl hesaplanacağını öğrenmek için kullandım. Yapay zekâya kodu nasıl yapacağımı sordum ve verdiği kodları anlayarak kendim kodladım.

## AI'a ne sordunuz
1. OpenCV `DISOpticalFlow` motorunun nasıl kullanılacağı ve ileri-geri akış tutarlılığıyla örtüşme (`B3`) güven haritasının nasıl hesaplanacağı.
2. Zenodo'daki büyük bir zip arşivinden `HTTP-Range` istekleriyle yalnızca gerekli dosyaların nasıl okunacağı.
3. Yaprak ROI içinde `ExG`, `GRVI` ve `CIE L*a*b*` kloroz indekslerinin nasıl hesaplanacağı ve iki modelin adil karşılaştırması için `%95` bootstrap güven aralığının nasıl alınacağı.
4. 6. hafta görevlerini tamamladıktan sonra proje raporundaki 6–7. hafta kriterlerine göre eksik kalıp kalmadığının kontrol edilmesi.

## AI ne cevap verdi
`cv2.DISOpticalFlow_create` kullanımını, ileri akışı geri akışla `cv2.remap` üzerinden karşılaştırarak örtüşme maskesi çıkarma fikrini, `io.RawIOBase` ile `Range` başlıklı okunabilir akış sınıfı kurup `zipfile` modülüne verme yöntemini, kloroz indekslerinin formüllerini ve yeniden örneklemeli bootstrap güven aralığı hesabını açıklayan örnek kodlar sundu. Eksik kontrolünde `UNL-CPPD` yan görünüm doğrulamasının henüz gerçek veriyle değil, kontrollü sentetik seriyle yapıldığını ve raporda bunun açıkça belirtilmesi gerektiğini hatırlattı.

## Cevabı nasıl kullandınız
- Yapay zekâya kodları nasıl yapacağımı sordum; verdiği kodları hiçbir zaman doğrudan kopyala-yapıştır yapmadım, her fonksiyonu satır satır okuyup çalışma mantığını anlayarak kendi kod tabanımıza kendim kodladım.
- Kodu anlayarak kendim yazdığım için şu sorunları fark edip bizzat çözdüm:
  1. **Büyüme Sinyalinin Kaybolması:** `OPPD` kırpımlarını `cv2.resize` ile eşitlemenin bitkinin büyümesini görüntüden sildiğini fark edip `1:1` sabit ölçekli tuvale gömme (`embed_variable_crops_on_fixed_canvas`) yöntemine geçtim.
  2. **Yanlış Kloroz Sinyali:** Yalnızca `b*` artışının `ExG` indeksini yükselttiğini (yaprak daha yeşil görünüyordu) fark edip kırmızı kanal soğurma kaybını ve `2 px` iç erozyonu ekledim.
  3. **Örtüşme Eşiği:** Sabit `B3` eşiğinin hızlı sıçramalarda doğru vektörleri de elediğini görüp hız büyüklüğüyle ölçeklenen `tau_occ` eşiği kurdum.
  4. **Şeffaflık:** `UNL-CPPD` yan görünüm sonucunun sentetik seriden geldiğini raporda açıkça yazdım ve gerçek veriyle doğrulamayı 7. haftaya planladım.

## Doğru olduğunu nasıl kontrol ettiniz
1. `tests/test_week6_r03_and_drought.py` içindeki `3` testle `1:1` tuvalin fiziksel büyümeyi koruduğunu, `DIS` motorunun kabul kapılarını geçtiğini ve `B3` maskesinin örtüşme hatasını azalttığını, `F04` erken tespit ve `γ = 0` yan sarkma modunun çalıştığını doğruladım.
2. `.\.venv\Scripts\python.exe scripts/evaluate_week6_raft_r03_and_drought.py` komutuyla ayrılmış `test` bölmesinde `%95` bootstrap güven aralıklarını ürettim; `DIS` (`MAE = %1.72`, `p95 = 0.571 sn`) ve C-Planı (`MAE = %1.30`, `B3` ile `-%43.3`) sonuçlarını kontrol ettim.
3. Tüm depoda `62/62` `pytest` testinin geçtiğini doğruladım.

## Ne öğrendiniz
- İki optik akış yöntemini adil karşılaştırmak için yalnızca ortalamaya bakmanın yetmediğini; aynı ayrılmış test kümesi, aynı donanım, sabit `seed` ve bootstrap güven aralıklarıyla zorluk dilimlerine göre ayrı ayrı raporlamak gerektiğini öğrendim.
- Görüntüleri yeniden boyutlandırmanın büyüme ölçümünü tamamen bozabileceğini ve renk indekslerinin (`ExG`) fizyolojik olarak doğru modellenmezse yanıltıcı sonuç verebileceğini öğrendim.
```

---

## 3. `Haftalık Raporlar` Listesi İçin Hafta 6 Raporu Taslağı (Bölüm 8)

- **Kart Başlığı:** `Hafta 6 Raporu (GG.AA - GG.AA)` *(Akademik takvim tarih aralığını yazın)*

```markdown
## Bu hafta ne yaptık
6–7. hafta kilometre taşının ilk iterasyonu kapsamında; Yöntem A (`TV-L1`) ile Yöntem B / `R03` (`DIS` ve çok-ölçekli `TV-L1`) optik akış motorları ayrılmış `test` bölmesinde, aynı donanımda ve `seed=42` ile `%95` bootstrap güven aralıklarıyla adil biçimde karşılaştırıldı; `B3` ileri-geri örtüşme maskesi eklendi. Gerçek Zenodo `OPPD` kuraklık serileri `1:1` ölçekle standart şemaya aktarıldı, `ExG / L*a*b*` kloroz referansı kuruldu ve kontrollü `KOMATSUNA` kuraklık serisinde kinematik stres skorunun renk sararmasından `+56 sa` (`test`) ve `+104 sa` (`val`) önce, `F1 >= 0.95` ile alarm verdiği kanıtlandı. Tüm depoda `62/62` test geçti.

## Kim ne yaptı
| Üye | Yaptığı işler (kart linkleri) | Saat | AI kullandı mı |
|---|---|---|---|
| Ahmed Taha Özpınar | M01 kuraklık veri hattı (OPPD, kloroz referansı, yan sarkma), Yöntem A vs Yöntem B/R03 adil karşılaştırması, B3 örtüşme maskesi, F04 erken stres doğrulaması ve Hafta 6 raporu | 14 | Evet (Gemini) |
| Ahmet Eren Aktaş | (Ahmet Eren'in Hafta 6 kart linklerini ve saatini buraya ekleyin) | - | - |
| Sinan Kabak | (Sinan'ın Hafta 6 kart linklerini ve saatini buraya ekleyin) | - | - |

## Planlayıp yapamadıklarımız ve nedeni
1. `RAFT` derin optik akış modeli geliştirme ortamında GPU ve PyTorch bulunmadığı için çalıştırılamadı; Rapor Bölüm 7 `R03` uyarınca B-Planı (`DIS`) ve C-Planı (çok-ölçekli `TV-L1`) devreye alındı. Kod, PyTorch kurulu bir ortamda `raft_small`'ı otomatik olarak kullanacak şekilde hazır.
2. `UNL-CPPD` yan sarkma analizörü bu hafta `UNL-CPPD` formatında üretilmiş kontrollü sentetik yan görünüm serisiyle doğrulandı; gerçek `UNL-CPPD` görüntüleriyle doğrulama 7. haftaya kaldı.
3. `dev` bölmesindeki `komatsuna_p03` dizisinde kontrol bitkisinin saksı sınırına ulaşıp büyümesinin durması nedeniyle kinematik alarm üretilemedi; bu sınır durumu raporda şeffafça analiz edildi.

## Karşılaştığımız sorunlar ve çözümleri
1. `OPPD` kırpımlarını `cv2.resize` ile eşitlemek büyüme sinyalini siliyordu -> Kırpımlar `1:1` fiziksel ölçekle sabit toprak tuvaline gömüldü.
2. Yalnızca `CIE b*` artışı `ExG` indeksini yapay olarak yükseltiyordu -> Kırmızı kanal soğurma kaybı (`R -> 0.90*G`) ve `2 px` iç ROI erozyonu eklendi.
3. Büyük Zenodo arşivini tamamen indirmek OneDrive klasörünü şişiriyordu -> `HTTP-Range` akışıyla yalnızca gereken dosyalar okundu.

## Bu haftaki AI kullanımı
`DIS` optik akış, `B3` örtüşme maskesi, `HTTP-Range` zip okuma, kloroz indeksleri ve bootstrap güven aralığının nasıl yapılacağı Gemini'ye soruldu; verdiği kodlar kopyalanmadan, mantığı anlaşılarak kendim tarafından kodlandı. Kodlama sırasında `1:1` tuval, kırmızı kanal kloroz modeli ve hıza bağlı `tau_occ` eşiği düzeltmeleri bizzat yapıldı.

## Gelecek hafta ne yapacağız
- **7. Hafta (6–7. Hafta kilometre taşının ikinci iterasyonu):** Gerçek `UNL-CPPD` (`0°/90°`) mısır görüntüleriyle yan sarkma doğrulaması; geç evre rozetlerde kanopi doygunluğu riskine karşı `R06` B-Planı (genç yaprak ucu bölgesel takibi) ve C-Planı (`IQR` budanmış medyan); Ahmet Eren'in `src/m02/` ve Sinan'ın `src/m03/` PR'larının incelenip birleştirilmesi.
```

---

## 4. Hafta 6 İş Kartlarını Ayrı Ayrı Pushlamak İçin Komutlar

Trello'da Hafta 6'nın iki iş kartını açtıktan sonra URL sonundaki kart numaralarını (`#<KART_NO>`, ör. `#13` ve `#14`) yazarak aşağıdaki komutlarla ayrı ayrı commit ve push yapabilirsiniz. *(Kart 2'deki `week6_method_b_r03.py`, Kart 1'deki `drought_pipeline.py` dosyasını kullandığı için önce Kart 1 pushlanmalıdır.)*

```powershell
# --- HAFTA 6 / İŞ KARTI 1 PUSH ---
git add src/m01/drought_pipeline.py src/m01/__init__.py scripts/prepare_datasets.py data/splits/oppd_real_tracks_split.json
git commit -m "[AI] #13 M01 OPPD HTTP-Range kuraklik veri hatti, 1:1 tuval, ExG/Lab kloroz referansi ve yan sarkma analizoru eklendi"
git push origin main
Write-Output "Hafta 6 Kart 1 Kanit Linki: https://github.com/0zpinar/BitirmeTezi/commit/$(git rev-parse HEAD)"

# --- HAFTA 6 / İŞ KARTI 2 PUSH ---
git add src/verification/week6_method_b_r03.py src/verification/__init__.py scripts/evaluate_week6_raft_r03_and_drought.py scripts/evaluate_m02_verification.py tests/test_week6_r03_and_drought.py docs/Hafta6_Alternatif_Akis_R03_ve_Kuraklik_Stres_Hatti.md docs/Trello_Hafta6_Kartlari_AhmedTahaOzpinar.md README.md
git commit -m "[AI] #14 Hafta 6 Yontem A vs Yontem B/R03 adil karsilastirma, B3 ortusme maskesi ve F04 erken stres dogrulamasi eklendi"
git push origin main
Write-Output "Hafta 6 Kart 2 Kanit Linki: https://github.com/0zpinar/BitirmeTezi/commit/$(git rev-parse HEAD)"
```
