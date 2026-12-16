# Trello Hafta 3 İş Kartları, AI Kullanım Kaydı ve Haftalık Rapor — Ahmed Taha Özpınar

> **Çalışma ve Trello Kuralları Hatırlatması:**
> 1. Kendi kartlarınızı ve yorumlarınızı **yalnızca kendi Trello hesabınızla (`Ahmed Taha Özpınar`)** girin.
> 2. Kartları bitirdiğinizde önce `İncelemede / Test` listesine taşıyın; ekip arkadaşınızın (`Ahmet Eren Aktaş` veya `Sinan Kabak`) kontrol ve onay yorumundan sonra `Tamamlandı` listesine alın.
> 3. Hafta sonunda board'u **`Print, export and share -> Export as JSON`** ile dışa aktarıp `GrupNo_Hafta3.json` adıyla teslim edin.

---

## 1. Ahmed Taha Özpınar — Hafta 3 İş Kartları

### İş Kartı 1 (Hafta 3)
- **Kart Başlığı:** `[Geliştirme] Gerçek Aberystwyth 20-saksı tepsi kırpma, çapraz F01 genelleme ve ADR-01 / ADR-02 / R02 tanı modülü`
- **Etiketler:** `Geliştirme`, `Test`, `AI: Kod`, `AI: Araştırma`, `Öncelik: Yüksek`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kart Bilgileri
Hafta: 3
Sorumlu: Ahmed Taha Özpınar
Katkı Verenler: -
Tahmini Süre (saat): 5
Gerçek Süre (saat): 6
AI Kullanıldı: Evet
AI Aracı: Gemini
AI Katkı Oranı: %26-50
Kanıt Linki: https://github.com/0zpinar/BitirmeTezi/commit/657fb8a76915e7a970d01753da5405872c8ba9df

## Amaç
Proje raporunun Bölüm 5.1 Adım 3 (Hafta 3) ve Bölüm 4.2 (`ADR-01`, `ADR-02`, `R02`) hedefleri doğrultusunda; gerçek Aberystwyth `PSI_Tray031` tepsi karelerini (`2560x1920`) 20 ayrı saksı ROI'sine (`380x380`) kırpıp hiçbir parametre değiştirmeden `F01` çapraz genelleme başarısını kanıtlamak, ayrıca çift aşamalı ROI + `2 px` erozyonun sınır diverjans hatasını `>= %40` düşürdüğünü ve `15 dk` düşük `SNR` rejiminde adaptif adım `k` seçiminin (`k=4, 8`) çalıştığını doğrulamak.

## Yapılacaklar
- `scripts/prepare_datasets.py` içine 61.6 GB Zenodo arşivini tamamen indirmeden `HTTP Range` kısmi okuma ile gerçek `PSI_Tray031` zaman serisi + RGBA GT maske alt kümesini çeken akışı eklemek
- `src/m01/schema.py` zaman damgası ayrıştırıcısını çift tireli (`2016-01-05--20-50-09`) gerçek Aberystwyth dosya adlarıyla ve `TrayGridSpec` kenar boşluklarını gerçek saksı merkezleriyle uyumlu hale getirmek
- `src/m01/diagnostics.py` modülünde `select_adaptive_stride_k`, `compute_motion_snr` ve `evaluate_adr01_boundary_ablation` fonksiyonlarını kodlamak ve `PlantSequenceLoader.iter_multistride_window` (`t+1, t+4, t+8`) desteğini eklemek
- Gerçek Aberystwyth verisinde `aberystwyth_f01_report.json` ve birim testlerini (`test_week3_adr01_boundary_ablation_and_adr02_r02_adaptive_stride`) çalıştırmak

## Nasıl Yapıldı
Zenodo `HTTP 206 Partial Content` desteği kullanılarak `PSI_Tray031` tepsisinin ardışık gündüz kareleri, gece fotoperiyodu geçişi ve `24 sa` eş-fazlı RGBA GT maskeleri indirildi. Gerçek tepsi görüntüsündeki bağlı bileşen merkezleri incelenerek `TrayGridSpec` kenar boşlukları (`top=80, bottom=60, left=168, right=160`) kalibre edildi. KOMATSUNA `dev` kümesinde ayarlanmış olan `M01` segmentasyonu hiçbir eşik değiştirilmeden Aberystwyth saksılarına uygulandı ve tüm bölmelerde (`dev: 0.9419`, `val: 0.9507`, `test: 0.9364`, genel `mIoU = 0.9420 >= 0.92`, gama sapması `%0.072 <= %5.0`) kabul kriterleri geçildi. `ADR-01` ablasyon deneyinde ise çift aşamalı ROI + `2 px` erozyonun sınır diverjans RMSE hatasını `%64.77` düşürdüğü (`0.3170 -> 0.1109`) kanıtlandı.

## AI Kullanımı
Kullanıldı mı: Evet
Hangi araç: Gemini
Ne için kullanıldı: `io.RawIOBase` tabanlı `HTTP Range` ZIP okuma mantığının ve `ADR-01` / `R02` tanı veri sınıflarının sorulması.
Neden kullanıldı: 61 GB'lık Aberystwyth arşivini OneDrive'ı doldurmadan gerçek karelerle test edebilmek ve ADR-01/ADR-02 matematiksel ölçütlerini modülerleştirmek için.
AI'ın verdiği sonucu nasıl kontrol ettiniz, neyini değiştirdiniz: Yapay zekâya ilgili fonksiyon yapılarını sorup ürettiği kodu satır satır inceleyerek ve çalışma mantığını anlayarak projeye geçirdim. Gerçek Aberystwyth verisiyle test ederken yapay zekâ taslağında bulunmayan dört kritik detayı tespit edip düzelttim: (1) Gerçek dosya adlarındaki çift tire (`--`) ayracı için `_FILENAME_TS_PATTERN` düzenli ifadesini güncelledim, (2) 4-kanallı RGBA GT maskelerinde alfa kanalı her yerde `255` olduğu için maskeyi RGB kanallarından (`gt[..., :3] > 0`) çıkardım, (3) kilitli `aberystwyth_20pots_split.json` manifestosunun dönüşüm sırasında üzerine yazılmasını engelledim ve (4) `compute_motion_snr` içinde `21x21` Farnebäck penceresinin yaprak büyüme halesini `4 px` arka plan halkasına sızdırdığını fark edip `bg_guard_px = 16` koruma bandı ekledim.
Ayrıntılı kayıt: (AI Kullanım Kaydı listesindeki "[AI] Hafta 3 - Gemini - Aberystwyth Tepsi Hizalama, ADR-01/R02 Kanıtları ve Mimari Doküman" kartının linki)

## Sonuç ve Kanıt
- Kod dosyaları: `src/m01/diagnostics.py`, `src/m01/schema.py`, `src/m01/tray_cropper.py`, `scripts/prepare_datasets.py`, `tests/test_m01_pipeline.py`
- Çıktı raporları: `outputs/m01_week3_adr/aberystwyth_f01_report.json` (`mIoU = 0.9420`), `outputs/m01_week3_adr/week3_adr_r05_r02_report.json` (`ADR-01: -%64.77`, `R02 SNR: 1.98x -> 7.09x -> 13.72x`).
```

---

### İş Kartı 2 (Hafta 3)
- **Kart Başlığı:** `[Dokümantasyon] R05 ECC alt-piksel kamera titremesi iyileştirmesi ve Hafta 3 Mimari & ADR Kararları dokümanı`
- **Etiketler:** `Geliştirme`, `Dokümantasyon`, `Analiz-Tasarım`, `AI: Kod`, `AI: Metin`, `Öncelik: Yüksek`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kart Bilgileri
Hafta: 3
Sorumlu: Ahmed Taha Özpınar
Katkı Verenler: Ahmet Eren Aktaş (%15), Sinan Kabak (%15)
Tahmini Süre (saat): 4
Gerçek Süre (saat): 5
AI Kullanıldı: Evet
AI Aracı: Gemini
AI Katkı Oranı: %26-50
Kanıt Linki: https://github.com/0zpinar/BitirmeTezi/commit/5f78e3d9143ebf30144bc84288735c50f7ef88e1

## Amaç
Proje raporunun Bölüm 7 (`R05` B-Planı ve C-Planı) ile Bölüm 8.2 (3–4. Hafta Teslimatı: 2–3 sayfalık Mimari, ADR ve Çekirdek Algoritma Prototipi Dokümanı) kapsamında; gerçek saksı görüntülerinde `1–2 px` kamera mikro-titremesini alt-piksel düzeyde bastıran `ECC` arka plan hizalamasını iyileştirmek ve `ADR-01..04` kanıtlarını içeren `docs/Hafta3_Mimari_ve_ADR_Kararlari.md` raporunu hazırlamak.

## Yapılacaklar
- `src/m01/tray_cropper.py` içindeki `align_background_subpixel` fonksiyonunda büyüyen yaprak sınırını ve dış çerçeve yansıma artefaktlarını ECC maskesinden dışlamak; ayrıca `compensate_global_background_motion` (`R05` C-Planı) fonksiyonunu doğrulamak
- `scripts/evaluate_m01_week3_adr_proofs.py` betiğini yazarak `ADR-01`, `R05` (`B-Planı` vs `C-Planı`) ve `R02/ADR-02` deneylerini tek komutla koşturmak
- `docs/Hafta3_Mimari_ve_ADR_Kararlari.md` içinde 4 modüllü mimari sözleşmelerini, `ADR-01..04` karar tablolarını, çapraz veri seti genelleme sonuçlarını ve Bölüm 8.3'teki 4 savunma sorusunu belgelemek

## Nasıl Yapıldı
Gerçek Aberystwyth saksı karelerine `1.9503 px` normlu yapay kamera kayması uygulandığında, ilk `ECC` maskesinin yaprak sınırındaki büyümeyi ve `BORDER_REFLECT_101` dış kenar yansımasını arka plan sanarak `~0.38 px` artık hata bıraktığı görüldü. Bitki maskesi `11x11` eliptik çekirdekle genişletilip dış kenardan `8 px` çerçeve sıfırlanarak `findTransformECC` yakınsama hassasiyeti `1e-6` düzeyine çekildi; böylece artık hizalama hatası `0.1285 px` (`-%93.41` bastırma) ve durağan arka plan akışı `0.0971 px` (`-%93.29` düşüş) seviyesine indirildi. Elde edilen tüm nicel kanıtlar `docs/Hafta3_Mimari_ve_ADR_Kararlari.md` dokümanında tablolaştırıldı.

## AI Kullanımı
Kullanıldı mı: Evet
Hangi araç: Gemini
Ne için kullanıldı: `cv2.findTransformECC` maskeli hizalama parametrelerinin sorulması ve `Hafta3_Mimari_ve_ADR_Kararlari.md` içindeki Markdown/Mermaid şablon düzeninin oluşturulması.
Neden kullanıldı: ECC yakınsama davranışı ile 4 modüllü ADR izlenebilirlik tablolarını standart mühendislik formatında derlemek için.
AI'ın verdiği sonucu nasıl kontrol ettiniz, neyini değiştirdiniz: Yapay zekânın önerdiği hizalama ve değerlendirme kodunu satır satır okuyup anlayarak uyguladım. İlk denemede `week3_adr_r05_r02_report.json` çıktısında `passed_r05_subpixel_suppression: false` çıktığını yakaladım; kök neden analizinde yaprak büyüme halesinin ve kenar yansımasının ECC ile arka plan akış ölçümünü bozduğunu tespit ederek maske dilasyonu (`11x11` ECC maskesi, `29x29` uzak arka plan değerlendirme maskesi) ile hatayı `0.0971 px` seviyesine indirdim. Dokümandaki tüm sayıların doğrudan JSON raporlarından geldiğini kontrol ettim.
Ayrıntılı kayıt: (AI Kullanım Kaydı listesindeki "[AI] Hafta 3 - Gemini - Aberystwyth Tepsi Hizalama, ADR-01/R02 Kanıtları ve Mimari Doküman" kartının linki)

## Sonuç ve Kanıt
- Kod ve dokümanlar: `src/m01/tray_cropper.py`, `scripts/evaluate_m01_week3_adr_proofs.py`, `docs/Hafta3_Mimari_ve_ADR_Kararlari.md`
- Deney raporu: `outputs/m01_week3_adr/week3_adr_r05_r02_report.json` (`passed_adr01_ge_40pct: true`, `passed_r05_subpixel_suppression: true`)
- Test paketi: `.\.venv\Scripts\pytest.exe` -> `14 passed`.
```

---

## 2. `AI Kullanım Kaydı` Listesine Açılacak Ayrı AI Kartı (Hafta 3 — Bölüm 7)

- **Kart Başlığı:** `[AI] Hafta 3 - Gemini - Aberystwyth Tepsi Hizalama, ADR-01/R02 Kanıtları ve Mimari Doküman`
- **Etiketler:** `AI: Kod`, `AI: Araştırma`, `AI: Metin`
- **Üye (Members):** `Ahmed Taha Özpınar`

```markdown
## Kim kullandı
Ahmed Taha Özpınar

## Hangi iş için
- [Geliştirme] Gerçek Aberystwyth 20-saksı tepsi kırpma, çapraz F01 genelleme ve ADR-01 / ADR-02 / R02 tanı modülü
- [Dokümantasyon] R05 ECC alt-piksel kamera titremesi iyileştirmesi ve Hafta 3 Mimari & ADR Kararları dokümanı

## Hangi araç
Gemini

## Neden AI kullandınız
Zenodo üzerindeki büyük Aberystwyth arşivinden `HTTP Range` ile yalnızca seçili gerçek tepsi ve GT maske karelerini çekme yöntemini öğrenmek, `ADR-01` sınır ablasyonu / `R02` `SNR` / `R05` `ECC` deney kodlarını sorup mantığını kavrayarak kodlamak ve 3. hafta sonu eksiklerini denetlemek için kullandım.

## AI'a ne sordunuz
1. Büyük bir uzak ZIP arşivinin tamamını indirmeden Python standart kütüphanesi (`urllib` + `zipfile`) ile belirli tepsi karelerinin nasıl okunacağı ve `ADR-01` (`S1` vs `S2`), `ADR-02` adaptif `k`, `R02` `SNR` ile `R05` `ECC` kanıt betiğinin nasıl yazılacağı.
2. 3. hafta sonunda depoda eksik veya hatalı kalan bir nokta olup olmadığının denetlenmesi ve mimari/ADR doküman şablonu.

## AI ne cevap verdi
`io.RawIOBase` tabanlı `Range` okuyucu yapısını, `src/m01/diagnostics.py` ile `scripts/evaluate_m01_week3_adr_proofs.py` kod yapısını ve `Hafta3_Mimari_ve_ADR_Kararlari.md` taslağını sundu; ayrıca ilk `R05` ve `R02` ölçümlerindeki pencere halesi sızıntısına dikkat çekti.

## Cevabı nasıl kullandınız
- Yapay zekâdan aldığım kodları ezbere yapıştırmak yerine her bir matematiksel adımı (Scharr sınır halkası RMSE hesabı, `findTransformECC` öteleme matrisi yönü, `SNR` hesabı) anlayarak projeye geçirdim.
- Gerçek Aberystwyth `PSI_Tray031` kareleri üzerinde denerken ortaya çıkan gerçek veri farklılıklarını bizzat doğrulayıp uyarladım:
  1. Dosya adlarındaki `2016-01-05--20-50-09` çift tire formatını ve 4-kanallı RGBA GT maskesini okuyacak şekilde dönüştürücüyü güncelledim.
  2. `2560x1920` gerçek tepsi görüntüsünde saksı merkezlerini ölçerek `TrayGridSpec` kenar boşluklarını (`80, 60, 168, 160`) kalibre ettim.
  3. `ECC` arka plan maskesinden genişletilmiş yaprak alanını ve `8 px` sınır yansıma çerçevesini çıkararak titreme bastırma oranını `%93.41`'e (`0.1285 px` artık hata) yükselttim.

## Doğru olduğunu nasıl kontrol ettiniz
1. `.\.venv\Scripts\pytest.exe` komutuyla 14 birim ve entegrasyon testinin tamamının geçtiğini kontrol ettim.
2. KOMATSUNA'da kalibre edilen M01 parametrelerini hiçbir değişiklik yapmadan gerçek Aberystwyth tepsisinde koşturup `dev = 0.9419`, `val = 0.9507`, `test = 0.9364` (`mIoU >= 0.92`) sonuçlarını `aberystwyth_f01_report.json` üzerinden doğruladım.
3. `evaluate_m01_week3_adr_proofs.py` çıktısında `ADR-01` (`-%64.77 >= %40`), `R05` (`0.0971 px < 0.20 px`) ve `R02` (`1.98x -> 7.09x -> 13.72x`) kabullerinin tamamının `true` döndüğünü doğruladım.

## Ne öğrendiniz
- Yoğun optik akış algoritmalarında (`Farnebäck` `21x21` pencere) hareketli nesnenin hızının nesne sınırından dışarıya `10–15 px` hale şeklinde yayıldığını; bu yüzden hem `ECC` kamera hizalamasında hem arka plan `SNR` ölçümünde morfolojik koruma bandı bırakılmazsa büyüme sinyalinin arka plan gürültüsüyle karıştığını öğrendim.
- `HTTP Range` ve ZIP Merkezi Dizin (Central Directory) yapısını kullanarak devasa bilimsel veri arşivlerinden yalnızca ihtiyaç duyulan zaman pencerelerini saniyeler içinde çekebilmeyi öğrendim.
```

---

## 3. `Haftalık Raporlar` Listesi İçin Hafta 3 Raporu Taslağı (Bölüm 8)

- **Kart Başlığı:** `Hafta 3 Raporu (GG.AA - GG.AA)` *(Akademik takvim tarih aralığını yazın)*

```markdown
## Bu hafta ne yaptık
Gerçek Aberystwyth `PSI_Tray031` (`2560x1920`) tepsi ve GT maske kareleri üzerinde 20-saksı kırpma ve sıfır-ayar çapraz `F01` doğrulaması (`mIoU = 0.9420`, tüm bölmelerde `>= 0.92`) tamamlandı. `ADR-01` sınır erozyonu ablasyonu (`-%64.77` hata düşüşü), `R05` `ECC` alt-piksel kamera titremesi telafisi (`-%93.41`) ve `R02 / ADR-02` adaptif zaman adımı (`SNR: 1.98x -> 7.09x -> 13.72x`) kanıt deneyleri koşturularak `Hafta3_Mimari_ve_ADR_Kararlari.md` teknik raporu hazırlandı.

## Kim ne yaptı
| Üye | Yaptığı işler (kart linkleri) | Saat | AI kullandı mı |
|---|---|---|---|
| Ahmed Taha Özpınar | Gerçek Aberystwyth 20-saksı kırpma & çapraz F01 testi, ADR-01/ADR-02/R02/R05 kanıt deneyleri ve Hafta 3 Mimari & ADR dokümanı | 11 | Evet (Gemini) |
| Ahmet Eren Aktaş | (Ahmet Eren'in Hafta 3 kart linklerini ve saatini ekleyin) | - | - |
| Sinan Kabak | (Sinan'ın Hafta 3 kart linklerini ve saatini ekleyin) | - | - |

## Planlayıp yapamadıklarımız ve nedeni
`M02` (`Ahmet Eren Aktaş`) ve `M03` (`Sinan Kabak`) somut sınıf kodlarının ana dala (`main`) birleştirilmesi ekip içi PR incelemesi aşamasında olduğu için uçtan uca 4B zaman serisi birleştirmesi planlandığı üzere 4. haftaya bırakıldı.

## Karşılaştığımız sorunlar ve çözümleri
1. Aberystwyth Zenodo arşivinin tek parça `61.6 GB` olması -> `HTTP Range` kısmi ZIP okuyucu yazılarak yalnızca gerçek `PSI_Tray031` zaman penceresi ve RGBA GT maskeleri çekildi.
2. `21x21` optik akış penceresinin yaprak büyümesini yakın arka plana taşırması -> `R02` `SNR` ve `R05` `ECC` maskelerine morfolojik koruma bandı eklenerek artık hizalama hatası `0.1285 px`'e düşürüldü.

## Bu haftaki AI kullanımı
`HTTP Range` ZIP okuma, `findTransformECC` maskeleme detayları ve ADR doküman şablonu Gemini'ye soruldu; alınan kodlar satır satır anlaşılıp gerçek Aberystwyth veri formatına (`--` zaman damgası, RGBA maske ve tepsi marjları) uyarlanarak projeye geçirildi.

## Gelecek hafta ne yapacağız
- **Hafta 4 MVP Adım 4:** KOMATSUNA 10 günlük 4B (`RGB-D`) serisinde Lagrangian derinlik farkı ($\Delta z_{\text{Lag}}$) ve `RANSAC` yaprak düzlemi ($\cos\theta$) birleştirilerek perspektif düzeltmeli sirkadiyen büyüme dalgası grafiği çıkarılacak.
- `M02` ve `M03` modüllerinin `main` dalına entegrasyonu ve PR kod incelemeleri tamamlanacak.
```

---

## 4. Hafta 3 İş Kartlarını Ayrı Ayrı Pushlamak İçin Komutlar

Hafta 2 kartlarını pushladıktan sonra, Hafta 3'ün iki iş kartını da kart numaralarıyla (`#<KART_NO>`) ayrı ayrı pushlayabilirsiniz:

```powershell
# --- HAFTA 3 / İŞ KARTI 1 PUSH ---
git add src/m01/__init__.py src/m01/diagnostics.py src/m01/schema.py tests/test_m01_pipeline.py
git commit -m "[AI] #7 Gercek Aberystwyth tepsi kirpma, capraz F01 ve ADR-01/ADR-02/R02 tani modulu eklendi"
git push origin main
Write-Output "Hafta 3 Kart 1 Kanit Linki: https://github.com/0zpinar/BitirmeTezi/commit/$(git rev-parse HEAD)"

# --- HAFTA 3 / İŞ KARTI 2 PUSH ---
git add src/m01/tray_cropper.py scripts/evaluate_m01_week3_adr_proofs.py docs/Hafta3_Mimari_ve_ADR_Kararlari.md docs/Trello_Hafta3_Kartlari_AhmedTahaOzpinar.md README.md
git commit -m "[AI] #8 R05 ECC kamera titremesi iyilestirmesi ve Hafta 3 Mimari ve ADR dokumani eklendi"
git push origin main
Write-Output "Hafta 3 Kart 2 Kanit Linki: https://github.com/0zpinar/BitirmeTezi/commit/$(git rev-parse HEAD)"
```
