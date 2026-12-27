# Canlı Final Savunması Sunum Senaryosu ve `PC GUI v2` Arayüz Sözlüğü

> **Kullanım Notu:** Bu belge 10. hafta danışman savunması öncesi ekip provası ve canlı gösterim sırasında ekran başında hızlı başvuru için hazırlanmıştır. GitHub `main` dalı zaten temiz ve nihai sürümde olduğu için bu kişisel sunum kılavuzunu isteğinize bağlı olarak yalnızca yerelde tutabilirsiniz.

---

# Bölüm 1: Adım Adım Canlı Sunum Senaryosu (~15 Dakika)

## 0. Sunumdan 3 Dakika Önce: Masaüstü Hazırlığı (Soğuk Başlangıç Sıfır Olsun)

İçeri girmeden önce bilgisayarınızda şu **3 pencereyi** hazır açın:

1. **Canlı Uygulama Penceresi (`4B Bitki Büyüme ve Erken Stres Analizi`):** Terminalde önceden başlatılmış ve varsayılan seri yüklenmiş olsun:
   ```powershell
   .\.venv\Scripts\python.exe scripts/launch_week9_pc_gui.py
   ```
2. **VS Code (Canlı kod değişikliği için 3 ekip üyesinin dosyaları sekmede açık):**
   - **Ahmed Taha:** `src/m01/preprocessing.py` (satır `30–33`) ve `scripts/run_week5_mvp.py` (satır `184`)
   - **Ahmet Eren:** `src/m02/engines.py` ve `src/m02/flow.py`
   - **Sinan Kabak:** `src/m03/kinematics.py` ve `src/m03/stres.py`
3. **Final Raporu PDF'i:** `Birlestirilmis_Final_Teknik_Raporu.pdf` (**Sayfa 17** `9.2 Eşzamanlı Kabul Testi İzlenebilirlik Matrisi` açık dursun).

---

## Adım 1 (`00:00 – 01:45`) — Açılış ve Çekirdek Problem *(Ahmed Taha)*

- **Ne söyleyeceksin:**
  > *"Hocam merhaba, projemizde zaman-atlamalı bitki görüntülerinden yapraktaki su/kuraklık stresini **gözle görülür sararma (kloroz) başlamadan en az 24 saat önce** tespit eden 4 modüllü (`M01 → M02 → M03 → M04`) bir 4B kinematik analiz sistemi geliştirdik. Klasik renk indeksleri sararmayı beklediği için geç kalıyor, 2B piksel alanı sayımı ise yaprak kameraya doğru eğildiğinde bunu sahte küçülme sanıyor. Biz elastik optik akış ve derinlik düzeltmeli diverjansla gerçek yüzey büyümesini ve turgor çöküşünü ölçüyoruz."*
- **Ne göstereceksin:** PDF **Sayfa 17**'deki `9.2 Eşzamanlı Kabul Testi İzlenebilirlik Matrisi`ni 15 saniye gösterip *"Ayrılmış `test` kümelerinde `F01–F05` ve `Q01–Q02` kabul kriterlerinin `7/7` tamamını geçtik, şimdi doğrudan canlı uygulamamız üzerinde gösterelim"* diyerek GUI penceresine geç.

---

## Adım 2 (`01:45 – 05:30`) — Canlı `PC GUI v2` Gösterimi: 4 Kusursuz Seri *(Ahmed Taha)*

> **Altın Sunum Kuralı:** Canlı GUI'de ilk açacağın seriler bitkinin **`%100`'ünü tertemiz maskeleyen 4 garanti seri** olsun: **`KOMATSUNA 4B`** → **`Aberystwyth (RGB)`** → **`Harici Fittonia (3.5 sa)`** → *(Adım 4'te)* **`NC State Mısır (NGB)`**. Çok karanlık ham pozlamalı **`NPEC Kinoa`** ile milimetrik Petri kabı **`ChronoRoot`** serilerini durup dururken ilk ekranda açma; hoca sorarsa PDF Sayfa 13–14'ten göster veya aşağıdaki hazır cevaplarla aç.

### 1. 4B RGB-D Benchmark Gösterimi (`KOMATSUNA · Kuraklık vs Kontrol (4B)`)
- Açık duran **`Görünüm`** sekmesinde 4 minimalist kartı soldan sağa tanıt:
  - **`1. Gerçek Görüntü`:** *"Bozulmamış, en-boy oranı korunmuş gerçek kamera karesi — yapraklar %100 genç yeşil."*
  - **`2. Yaprak Sınırı ve Hareket`:** *"`M01` maskesi bitkinin tamamını eksiksiz çıkarıyor; `ADR-01` `2 px` sınır erozyonu, B-spline Green konturu ve `M02` hareket vektörleri."* *(İpucu: Üstten `Yöntem: Farnebäck` seçersen güvenin `%73`'e çıkıp `Düşük Güven` yazısının kaybolduğunu canlı gösterebilirsin.)*
  - **`3. Büyüme Haritası`:** *"4B diverjans ısı haritası; `Green Tutarlılığı` kartında alan ve sınır integrali uyumu `%99`'un üzerinde (`F03 ≥ %95`)."*
  - **`4. Büyüme ve Stres Eğrisi`:** *"Turuncu eğri `Φ_stres(t)` indeksimiz; `1.65` kesikli eşiği aştığında yaprakta tek bir sararma başlamadan **`+56 saat` önce (`F1 = 0.9508`)** stres alarmı üretiyor."*
- Klavyeden **`→`** ve **`Space`** tuşlarıyla kareleri oynat; üstteki **`Kare ve Tepki`** kartını işaret et (*"Uçtan uca `Tkinter` çizim süremiz `p95 ≈ 9–20 ms`, `F05 ≤ 200 ms` hedefinin 10 kat altında"*).

### 2. Görsel Olarak En Kusursuz Rozet ve Harici Canlanma Kanıtı
- **`Aberystwyth · Rozet Yaprak (RGB)`** seç:
  > *"Burada tüm yaprak rozeti `%100` maskeli, `TV-L1 Güven %81` (`Düşük Güven` uyarısı yok) ve `Green Tutarlılığı %99.9`. Gerçek saksı toprağında yosunları reddedip her yaprağın hareketini net ölçüyoruz."*
- Ardından harici dış veri kanıtı olarak **`Harici · Fittonia Sulama Sonrası Canlanma (3.5 sa)`** seç:
  > *"4 benchmark grubumuzdan tamamen bağımsız, sıfır parametre ayarlı dış verimiz: solmuş *Fittonia* sulanıp 3.5 saatte hızla dikleşirken tüm yaprak kümesi maskeli (`TV-L1 Güven %63`, `Green %99.5`) ve birincil `TV-L1` motorumuz bunu kuraklık sanmıyor (`Φ = 1.28 < 1.65`, **`0` yanlış alarm**). Ayrıca 24 günlük 2-fazlı kasıtlı ekstrem Wageningen NPEC Kinoa kuraklık kanıtımız da final raporumuzun 13–14. sayfalarında (Fittonia kanıtı 15. sayfada) yer alıyor."*

### 3. Şeffaflık ve Determinizm (`Karşılaştırma & Kayıtlar` Sekmesi)
- **`Karşılaştırma & Kayıtlar`** sekmesine tıkla:
  - Alttaki **`Atlanan Kare Kayıtları (M01 / Q02 Şeffaflık)`** tablosunu göster: *"Bebek fide, karanlık gece karesi, aşırı pozlama veya bozuk kareleri gizlemiyoruz; `M01` bunları `ERR_INVALID_FRAME` koduyla yalıtıp seriyi çökertmeden devam ediyor."*
  - Sağ üstteki **`Rapor`** butonuna ve `CLI = GUI SHA-256` sütununa işaret et: *"Masaüstü arayüzü ile komut satırı çıktılarımız `%100` bit-bit aynı `SHA-256` özetini üretir."*

---

## Adım 3 (`05:30 – 08:15`) — `M02` Elastik Optik Akış ve Adil Karşılaştırma *(Ahmet Eren Aktaş)*

- **Pas Cümlesi *(Ahmed Taha)*:** *"`M01`'den çıkan ışık-dengeli ve toprak-nötrlenmiş kare çiftini `M01Output` sözleşmesiyle Ahmet Eren'in `M02` modülüne devrediyoruz."*
- **Ahmet Eren'in Gösterimi:**
  1. GUI'de **`Yöntem`** açılır menüsünü (`TV-L1`, `R03 DIS`, `Farnebäck`) gösterip VS Code'da `src/m02/engines.py` ve `src/m02/flow.py` üzerinden 4 kritik bileşeni özetler: yerel kontrast (`norm`), parlama silme (`remove_glare`), maskeden kaba-ince afin ön-hizalama (`compute_flow_prealigned`, `TV-L1`'i `~5×` hızlandırır) + toprak takası (`bg_swap`) ve ileri-geri güven haritası (`reliability_map`, örtüşen yaprakların `%82–89`'unu yakalar).
  2. **Kritik Mühendislik Sentezi:** *"48 çiftlik adil testte `TV-L1 (TAM)` `EPE = 0.42 px` (`p = 0.0004`) ile `Farnebäck`'ten üstün; ancak düşük çözünürlüklü düz yapraklı gerçek `KOMATSUNA`'da (`295` çift) `Farnebäck (TAM)` daha yüksek maske taşıma `IoU`'su (`0.923` vs `0.880`) verdi. Tek evrensel motor olmadığı için GUI'de üçünü de sunuyoruz."*

---

## Adım 4 (`08:15 – 11:00`) — `M03` Kinematik Türev, Maskeli Yumuşatma ve Mısır Stresi *(Sinan Kabak)*

- **Pas Cümlesi *(Ahmet Eren)*:** *"`M02Output` hız ve güven tensörlerini Sinan'ın `M03` kinematik ve erken stres modülüne aktarıyoruz."*
- **Sinan'ın Gösterimi:**
  1. VS Code'da `src/m03/kinematics.py` içindeki `_maskeli_yumusat` (`PR #11`) çözümünü gösterir: *"Ahmet Eren'in çapraz testinde klasik Gauss yumuşatmanın kenardaki sıfır toprak hareketini içeri karıştırıp `%7.9` hata yaptığını yakaladık; önce türev alıp sonra yalnızca yaprak pikselleriyle normalize yumuşatma yaparak en kötü hatayı **`%7.9 → %0.07`**'ye düşürdük."* Ayrıca iç doku kaybolduğunda (`R01`) sınırdan Green ölçümünün doğru büyümeyi koruduğunu belirtir.
  2. GUI'de **`Seri`** menüsünden **`NC State Mısır · Kuraklık (NGB)`** seçilir ve `src/m03/stres.py` anlatılır: *"Deneme 1'de renk alarmından en az **`+7 gün` önce** tespit yaptık; Deneme 3'te ise bitki boy farkından kaynaklanan yüzde yanılsamasını piksel büyüme miktarına geçerek çözdük (güvenilir `2–3` çiftinde **`F1 = 1.00`**, toplamda `0.86`). Ayrıca `M01` için yazdığım `12` sınır testinin tamamı (`tests/test_m01_capraz_sinan.py`) sıfır çökmeyle geçti."*

---

## Adım 5 (`11:00 – 15:00`) — Hocanın 2 Zorunlu Canlı Sınavı *(Danışman Kontrolü)*

### Sınav 1: "Beklenmedik veya Bozuk Bir Girdide Sistem Ne Yapıyor?"
- **Hamle A (GUI üzerinde 5 saniye):** GUI'de üstteki **`Klasör...`** butonuna tıkla ve içinde `timestamps.csv` olmayan bir klasörü (ör. `docs`) seç.
  - **Sonuç:** Uygulama **çökmez**, kullanıcıya temiz uyarı penceresi açar ve arka planda `ERR_INVALID_DIRECTORY` kodlu `error_dump.json` yazar.
- **Hamle B (Hoca kendi USB'sinden fotoğraf klasörü veya `.mp4` video verirse):**
  ```powershell
  .\.venv\Scripts\python.exe scripts/import_external_plant_data.py --input <HOCANIN_KLASOR_VEYA_VIDEOSU> --out-dir data/processed/external_custom/juri_test --dt-hours 1.0 --run-check
  ```
  Ardından GUI'de **`Klasör...`** ile `data/processed/external_custom/juri_test` klasörünü seçip canlı oynat.
- **Hamle C (`0`-bayt PNG, `NaN/Inf`, boyut farkı, karanlık kare stres bataryası — 3 saniye):**
  ```powershell
  .\.venv\Scripts\pytest.exe tests/test_m01_capraz_sinan.py -q
  ```

### Sınav 2: "Şimdi Kodda Bir Parametreyi Değiştirip Sonucunu Canlı Gösterin"
- **Ahmed Taha İçin En Hızlı ve Garantili Canlı Kod Değişikliği (30 saniye):**
  1. `src/m01/preprocessing.py` dosyasında **satır `30`**'a git:
     ```python
     min_brightness: float = 15.0  # -> canlı olarak 90.0 yapıp kaydet (Ctrl+S)
     ```
  2. Terminalde hemen Sinan'ın çapraz testini çalıştır:
     ```powershell
     .\.venv\Scripts\pytest.exe tests/test_m01_capraz_sinan.py -q
     ```
     **Yorumun:** *"Karanlık eşiği `15`'ten `90`'a çektiğimiz anda loş ama geçerli sera karesi artık `M01` kalite kapısında `ERR_INVALID_FRAME` ile reddedildi."*
  3. Hemen `Ctrl + Z` → `Ctrl + S` ile `15.0`'a geri al ve komutu tekrar çalıştır → **`12 passed`**!
- **Alternatif Hamle (`ADR-01` toprak nötrleme kanıtı):** `scripts/run_week5_mvp.py` satır `184`'te `pre_flow_roi_isolation=True` → `False` yapıp `--ver-pairs 4` ile çalıştır, sınır hatasının sıçradığını gösterip `Ctrl + Z` ile geri al.

---

## Kapanışta Puan Kazandıran Mühendislik Dürüstlüğü Notu (Son 30 Saniye)
> *"Hocam son olarak bilimsel dürüstlük gereği hiçbir sınır vakasını gizlemedik: `komatsuna_p01` test bitkisinin sol kenarındaki yeşil su borusunu (`mIoU = 0.9133`) veri sızıntısı (test leakage) yapmamak için test kümesine bakıp elle yamamadık; yine ağır gölge/örtüşme altındaki tam zincir sınırımızı `1 strict xfail` olarak açıkça raporladık."*

---

# Bölüm 2: `PC GUI v2` Arayüz ve Terimler Sözlüğü

## 1. Üst Araç Çubuğu (Kontroller ve Yöntemler)

| Ekrandaki Yazı | Ne İşe Yarıyor / Hocaya Nasıl Açıklanır? |
|---|---|
| **`Seri`** | 4 uluslararası benchmark grubunu (`KOMATSUNA`, `Aberystwyth`, `NC State Mısır`, `OPPD`, `ChronoRoot`) ve 4 harici doğrulama serisini (`2-Fazlı Kinoa Pasto/Bastille`, `Hiç Kurumayan Kontrol`, `Fittonia Canlanma`) tek tıkla yükler. |
| **`Klasör...`** | Bilgisayardaki herhangi bir standart bitki klasörünü (`rgb_XXXX.png` + `timestamps.csv`) seçip canlı analiz eder. Bozuk klasör seçilirse çökmeden uyarı verir (`Q02`). |
| **`Yöntem: TV-L1`** | **(Ana Yöntemimiz — Yöntem A):** Yaprak kenarlarını keskin koruyan elastik optik akış motoru. Dokulu yaprakta, yoğun örtüşmede ve hızlı harekette en güvenilir motordur. |
| **`Yöntem: R03 DIS`** | **(Hızlı CPU Yedeği — Yöntem B / R03):** GPU gerektirmeyen çok hızlı (`~2.4×`) yoğun ters arama motoru. |
| **`Yöntem: Farnebäck`** | **(Klasik Taban Çizgisi — Baseline):** Polinom açılımlı klasik optik akış; karşılaştırma referansıdır ve düşük çözünürlüklü düz yapraklarda (`KOMATSUNA`) güçlüdür. |
| **`Analiz Et` / `PNG` / `Rapor`** | **`Analiz Et`** seçili seriyi yeniden koşturur; **`PNG`** ekrandaki 4'lü paneli yüksek çözünürlüklü resim olarak kaydeder; **`Rapor`** tüm sayısal JSON/CSV metriklerini ve `SHA-256` özetini dışa aktarır. |

---

## 2. Üstteki 4 Özet Kartı (KPI Şeridi)

| Kart Başlığı | Örnek Değer | Anlamı ve Projedeki Rolü |
|---|---|---|
| **`Ortalama Büyüme`** | `+0.01434 /sa` | Bitkinin tüm seri boyunca perspektif ve 3B derinlik düzeltmeli **gerçek yüzeysel büyüme hızıdır** (`∇ · V`, birim: `1/saat`). Pozitif (`+`) yaprağın genişlediğini (`+0.014 ≈ saatte +%1.4`), negatif (`-`) ise solup büzüldüğünü gösterir. |
| **`Stres Durumu`** | `Normal (Φ 1.28)` veya kırmızı `ALARM (288 sa · Φ 3.82)` | Bitkinin erken kuraklık stres indeksidir (`Φ_stres`). Sağlıklı referansa göre büyüme yavaşlaması ve yaprak sarkmasını tek skorda birleştirir. **`1.65` eşiğini üst üste 2 adımda** aşarsa kırmızı `ALARM` yanar ve kaçıncı saatte yakaladığını yazar. |
| **`Green Tutarlılığı`** | `%99.4` | **(`F03` Kabul Kriteri — Hedef `≥ %95`):** Matematikteki **Green Teoremi** sağlamasıdır. Yaprağın *içindeki* tüm piksellerin büyüme toplamı ile yaprağın *dış sınır çizgisinden* dışarı taşan hareketin toplamını karşılaştırır. `%99` çıkması, *"hesapladığımız hız alanı matematiksel olarak %99 tutarlı, gürültü değil"* demektir. |
| **`Kare ve Tepki`** | `24 kare · 9 ms` | Seride kaç analiz karesi olduğunu (`24 kare`) ve kaydırıcıyı hareket ettirdiğinde ekranın **kaç milisaniyede (`9 ms`)** güncellendiğini canlı ölçer. Rapordaki **`F05 ≤ 200 ms`** akıcı arayüz şartını kanıtlar. |

---

## 3. `Görünüm` Sekmesindeki 4 Görsel Panel

| Panel & Sağ Üst Rozeti | İçindeki Çizgiler ve Renkler Ne Anlatıyor? |
|---|---|
| **`1. Gerçek Görüntü`**<br>`Adım 10/18 · 1.9 sa` | Hiçbir renk filtresi uygulanmamış, en-boy oranı bozulmamış **gerçek kamera fotoğrafı**. Sağ üstte kaçıncı adımda olunduğu ve deney başlangıcından itibaren geçen saat (`sa`) yazar. |
| **`2. Yaprak Sınırı ve Hareket`**<br>`TV-L1 · Güven %67` | • **İnce yeşil çizgi:** `M01`'in topraktan ayırdığı yaprak maskesi (`ROI`).<br>• **Açık mavi çizgi:** Green teoremi sınır akısının hesaplandığı pürüzsüz B-spline konturu.<br>• **Sarı oklar:** Yaprak dokusunun bir sonraki kareye doğru hareket yönü.<br>• **`Güven %...`:** `M02` akışı ileri (`t→t+1`) ve geri (`t+1→t`) çift yönlü hesaplar; gidip döndüğünde aynı noktaya düşen (örtüşmeyen) sağlam piksellerin oranıdır. **`%50`'nin altına** düşerse sağ altta kırmızı **`Düşük Güven`** uyarısı çıkar. |
| **`3. Büyüme Haritası`**<br>`Green %99.5` | Yaprağın hangi bölgesinin büyüyüp hangi bölgesinin büzüldüğünü gösteren 4B diverjans ısı haritası:<br>• **Kırmızı / Sarı (`+`):** Hızlı genişleyen yaprak bölgeleri.<br>• **Yeşil (`0.00`):** Durağan bölgeler.<br>• **Mavi / Lacivert (`-`):** Büzülen, kıvrılan veya sarkan bölgeler. |
| **`4. Büyüme ve Stres Eğrisi`**<br>`Φ = 0.17` veya `STRES ALARMI · Φ 1.76` | • **Mavi çizgi:** Saatlik büyüme hızı eğrisi (`/sa`).<br>• **Turuncu çizgi:** Erken stres skoru eğrisi (`Φ`).<br>• **Kırmızı yatay kesikli çizgi (`1.65`):** Stres alarm eşiği (turuncu çizgi bunun üstünde kalıcı olursa alarm çalar).<br>• **Gri dikey şerit / kesikli gri çizgi:** `≥ 6 saat` gece karanlığı veya veri kopması boşluğu (uydurma veri çizilmediğini gösterir).<br>• **İnce dikey çizgi ve noktalar:** O an ekranda baktığın karenin grafikteki konumu. |

---

## 4. `Karşılaştırma & Kayıtlar` Sekmesindeki Terimler

### A. Üst Tablo: `3 Akış Motoru Karşılaştırması (seed=42)`
**`3 Motoru Karşılaştır`** butonuna bastığınızda aynı bitkiyi üç algoritmayla arka arkaya çalıştırıp kıyaslar:

| Sütun | Örnek | Ne Anlama Geliyor? |
|---|---|---|
| **`Motor`** | `Yöntem A (TV-L1)` | Koşturulan optik akış algoritması (`Baseline Farnebäck`, `Yöntem A TV-L1`, `Yöntem B / R03 DIS`). |
| **`Geçerli / Atlanan`** | `51 / 8` | Analiz edilen sağlam kare çifti sayısı (`51`) / `M01` kalite kapısında elenen sorunlu veya karanlık kare çifti sayısı (`8`). |
| **`Ort. Büyüme`** | `+0.01434` | O motorun bulduğu ortalama 4B büyüme hızı (`1/saat`). |
| **`Green`** | `%99.4` | O motorun Green teoremi iç-dış integral tutarlılığı (`≥ %95` hedefi). |
| **`Güven`** | `%73` | Yaprak piksellerinin ortalama ileri-geri akış güvenilirlik yüzdesi. |
| **`Zirve Φ / Alarm`** | `3.82 (@288.0h)` veya `1.28 (Normal)` | Ulaşılan en yüksek stres puanı ve kalıcı alarm tetiklendiyse kaçıncı saatte (`@288.0h`) tetiklendiği. |
| **`Süre [sn]`** | `17.24` | Tüm serinin o motorla toplam çalışma süresi (saniye). |
| **`CLI = GUI SHA-256`** | `OK ba326441f5` | **(`F05` Determinizm Kanıtı)** Aynı veriyi hem komut satırı (CLI) hem arayüz (GUI) modunda çalıştırıp raporların `SHA-256` özetini kıyaslar. **`OK`** yazması iki çıktının tek bir bit bile değişmeden `%100` özdeş olduğunu kanıtlar. |

### B. Alt Tablo: `Atlanan Kare Kayıtları (M01 / Q02 Şeffaflık)`
Sistemin çökmeden yalıttığı sorunlu kareleri ve **neden elendiklerini** şeffafça gösteren tablodur:

- **`Kare Çifti` (`rgb_0005 → rgb_0006`):** Elenen ardışık iki fotoğraf.
- **`Δt [sa]`:** İki fotoğraf arasındaki saat farkı.
- **`Hata Kodu` Anlamları:**
  - **`0 Hata`:** Hiçbir kare elenmedi, tüm seri tertemiz işlendi.
  - **`ERR_INVALID_FRAME`:** Fiziksel olarak analize uygun olmayan kare — zifiri karanlık gece çekimi (`parlaklık < 15`), patlamış LED ışığı (`≥ 248`), boş saksı / çok küçük fide (`alan < %1`) veya `2×` periyodu aşan büyük zaman kopması.
  - **`ERR_CORRUPT_INPUT`:** Diskte bozulmuş / yarım kalmış (`0` bayt) resim dosyası veya sensörden gelen `NaN / Inf` bozuk sayısal veri.
  - **`ERR_RESOLUTION_MISMATCH`:** Dizi ortasında farklı çözünürlükte (`320×240` vb.) çekilmiş uyumsuz kare.
  - **`ERR_INVALID_DIRECTORY`:** `timestamps.csv` içermeyen geçersiz klasör seçimi.

---

# Bölüm 3: Kritik Jüri Soruları ve Kavram Eşleştirme Kalkanı

## 1. Hoca Klasik Görüntü İşleme Terimiyle Sorarsa ("O Ne?" Dememek İçin)

| Hocanın Sorabileceği Kaba / Klasik Terim | Bizim Projedeki Adı ve Tek Cümlelik Cevabın |
|---|---|
| **Maskeleme / Bölütleme (*Segmentation*) / Eşikleme (*Otsu*)** | **`M01` ROI Segmentasyonu:** Yaprağı topraktan ayırma adımımız (`RGB`: `ExG + CIE L*a*b* + Otsu`, `NGB` mısır: `NDVI_NGB`, `NIR`: ters polarite; birleşik `test mIoU = 0.9306`). |
| **Bağlı Bileşen Analizi (*Connected Components*)** | **`Tip-2` Yosun Eleme:** Saksı kenarındaki yeşil yosun lekelerini ana bitki rozetinden ayırıp silmek için bağlı bileşen + merkeze uzaklık kısıtı (`%100` yosun reddi). |
| **Morfolojik İşlemler (*Erosion*, *Dilation*, Açma–Kapama)** | Maske temizliğinde açma/kapama, hizalamada yaprağı dışlamak için genişletme (*dilation*) ve **`ADR-01`**'de sınır hatasını kesmek için **`2 px` aşındırma (*erosion*)** (`-%64.77` sınır hatası). |
| **Görüntü Onarma / Parlama Silme (*Inpainting*)** | **`Tip-4` Speküler Parlama Yamama:** Islak yapraktaki beyaz LED yansımalarını (`≥ 250`) Telea *inpainting* ile komşu dokudan onarma (`EPE -%36.8`). |
| **Görüntü Hizalama / Kamera Stabilizasyonu (*Registration*)** | **`R05` Mikro-Titreme Telafisi:** Yaprak maskesini dışlayıp yalnızca sabit saksı/toprak üzerinden `ECC` (`ORB+RANSAC` yedekli) hizalama (`-%93.41` titreme düşüşü). |
| **Renk Uzayı / Işık Dengeleme / Histogram Eşitleme (*CLAHE*, *Retinex*, *Gama*)** | `RGB → CIE L*a*b*`, toprağa çıpalı gama eşitleme, Retinex ve `CLAHE` yerel histogram eşitleme (`γ = 1.38` sapması `%0.178`); HD karelerde `256`-girişli **`LUT`** + `0.5×` **Görüntü Piramidi** (`Q01: 1.20–1.25 sn`). |
| **3B Derinlik (*RGB-D*) / Düzlem Uydurma (*RANSAC*) / Kalibrasyon** | **`ADR-03`:** `Z ≤ 0` delik ve `3 px` uçuşan piksel temizliği, `RANSAC` ile yaprak eğimi (`cos θ`) hesabı ve arka plan En Küçük Kareler derinlik çıpalaması (`RMSE: 243.2 → 1.68 mm`). |
| **Train–Val–Test Ayrımı / Veri Sızıntısı (*Data Leakage*) Önleme** | **`Plant-ID Disjoint Split`:** Aynı fiziksel bitkinin hiçbir karesi hem geliştirme (`dev`) hem test (`test`) kümesine düşmez (`%60 / %20 / %20`). |
| **Sentetik Veri / Simülasyon / Yer Gerçeği (*Ground Truth*)** | **`T-VER-01`:** Cevabı matematiksel olarak kesin (`∇ · V = 2α`) `500` çiftlik merkez-odaklı büyüme ve 3B sarkma simülatörü. |
| **Ablasyon Çalışması (*Ablation Study*)** | **Tablo 6.2:** `B1` (Maskeleme), `B2` (Işık), `B3` (Örtüşme Güveni), `B4` (4B Derinlik) bileşenlerini tek tek kapatıp açarak her birinin katkısını sayılarla kanıtladığımız kontrollü deney. |
| **Çoklu İş Parçacığı (*Multithreading*), Önbellekleme (*Caching*) & Determinizm** | Analiz arka plan `Thread + Queue`'da çalışır, kareler RAM'de önbelleklenir (`9–20 ms ≤ 200 ms`), CLI ve GUI **`%100 SHA-256`** bit-bit özdeştir (`F05`). |
| **Dağılım-Dışı (*Out-of-Distribution*) / Sıfır-Ayar (*Zero-Shot*) Test** | Hiç parametre değiştirmeden 2-fazlı Wageningen NPEC Kinoa (`Büyüme → Kuruma`) ve Wikimedia *Fittonia* (`3.5 sa` sulama canlanması) dış veri testleri. |

---

## 2. Kritik Soru: "Bazı Fotoğraflarda Alt Yapraklar veya Uçları Sarı — Zaten Kurumuş Demek Değil mi?"

- **Doğal Yaşlanma (*Senescence*) vs. Gerçek Kuraklık Stresi:**
  - Harici **NPEC Kinoa** bitkileri deneyde ekimden sonraki `37.–60.` günlerde ve tepesinde çiçek/tohum salkımı çıkarıyor.
  - **Her gün düzenli sulanan sağlıklı kontrol saksısında bile (`POT38`, `POT09`)** bitki boy atarken en altta gölgede kalan ilk yaşlı yapraklar doğal olarak sararır; ama üst ve orta gövde gürül gürül büyümeye devam eder (`POT38` yeşil alanı `7.4×` büyür). Yani bu **kuraklık değildir**.
  - **Susuz kalan kuraklık bitkisinde (`POT13`, `POT51`)** ise tüm bitkinin büyümesi durur, turgor basıncı çöküp silüet büzülür (`-%16.5` ve `-%21.3`) ve bundan **günler sonra** (`9–15 Ocak` son kareler) orta/üst yapraklar tamamen sararır.
- **Hocaya Vereceğin En Güçlü Cevap:**
  > *"Hocam tam da bu yüzden klasik 'sarı piksel / renk' yöntemi yetersiz kalıyor. Renk baksaydık düzenli sulanan sağlıklı kontrol bitkisinde de alttaki doğal yaşlanan sarı yaprakları görüp yanlış kuraklık alarmı verecekti. Bizim kinematik sistemimiz tüm kanopinin büyüme hızına ve büzülmesine baktığı için sağlıklı kontrolde **`0` yanlış alarm** veriyor; susuz `Pasto` bitkisinde ise orta yapraklar henüz yemyeşilken (`3–4 Ocak`, `288. saat`), yani yoğun sararmadan yaklaşık **8–10 gün önce** erken stres alarmını yakalıyor."*
- **Diğer Seriler İçin Hızlı Not:**
  - Hiç yaşlı sarı yaprak içermeyen `%100` genç yeşil yaprak göstermek istersen **`KOMATSUNA · Kuraklık vs Kontrol (4B)`** (`+56 sa` erken tespit) ve **`Aberystwyth · Rozet Yaprak (RGB)`** serilerini aç.
  - **`NC State Mısır · Kuraklık (NGB)`** serisindeki turuncu/kızıl-sarı görünüm kuruma değil, kameranın **Yakın Kızılötesi (`NGB`, kırmızı kanal = NIR)** tarım kamerası olmasındandır.
  - **`3. Büyüme Haritası`** panelindeki sarı/kırmızı renkler yaprak rengi değil ısı haritasıdır (**sarı/kırmızı = hızlı büyüme**, **mavi = büzülme**).

---

## 3. Kritik Soru: "Ekranda Neden Sıkça `Düşük Güven` Yazıyor? Bu Bir Başarısızlık mı?"

- **Hayır — Başarısızlık Değil, Bilinçli Kurulan Çok Sıkı Kalite Kalkanı:**
  - Sistem bir yaprak pikseline **"Güvenilir"** demek için iki sert elemeden geçirir (`src/m03/analyzer.py`):
    1. **`ADR-01` (`2 px` kenar erozyonu):** Yaprağın en dış `2 px` sınırı toprakla karışmasın diye doğrudan çıkarılır (ince yapraklarda alanın `%20–30`'u baştan güvenlik payı olarak kesilir).
    2. **`B3` İleri–Geri `0.5 Piksel` Testi:** Akış hem ileri (`t→t+1`) hem geri (`t+1→t`) hesaplanır; başladığı yere **yarım pikselden (`0.5 px`) fazla sapan** her piksel (*örtüşmüş/belirsiz*) hesaptan atılır.
  - Kalan sağlam piksel oranı **`< %50`** olursa şartname kuralı (`Q02` / `WARN_LOW_CONFIDENCE`) gereği şeffaf uyarı olarak **`Düşük Güven`** yazılır.
- **Neden Çoğu Gerçek Seride `< %50` Çıkıyor?**
  1. `24 saatlik` serilerde (Kinoa, Mısır) yapraklar büyüyüp birbirini örttüğü için piksellerin yarısından fazlasının `0.5 px` hassasiyetle geri dönmemesi fiziksel olarak doğaldır.
  2. Düşük çözünürlüklü düz yapraklı `KOMATSUNA`'da ana motor **`TV-L1`** uydurma akış üretmemek için muhafazakâr davranır (`Güven ≈ %41`). **Canlı Demo Hamlesi:** Aynı seride üstten **`Yöntem: Farnebäck`** veya **`R03 DIS`** seçersen güvenin **`%73–%74`'e çıkıp `Düşük Güven` rozetinin kaybolduğunu** hocaya canlı gösterebilirsin!
- **Hocaya Vereceğin En Güçlü Cevap:**
  > *"Hocam `Düşük Güven` bir hata değil, şartnamemizdeki `WARN_LOW_CONFIDENCE` şeffaflık uyarısıdır. Şüpheli veya üst üste binmiş pikselleri hesaba katsaydık `Tip-1` örtüşme hatamız `%24.8`'e çıkıyordu; sistemimiz şüpheli pikselleri çöpe atıp yalnızca `0.5 px` gidiş-dönüş testini geçen en sağlam piksellerin ortancasıyla (`median` + `R06`) hesap yaptığı için hata **`%4.75`'e** iniyor. Hemen altındaki **`Green Tutarlılığı`'nın `%99+` çıkması** da kalan sağlam piksellerle yapılan büyüme hesabının matematiksel olarak tam tutarlı olduğunu kanıtlıyor."*

---

## 4. Kritik Soru: `Atlanan Kare Kayıtları` Tablosundaki `"Bitki alanı kabul eşiğinin altında (< %1.0)"` Ne Demek?

- **Ne Anlama Gelir (`src/m01/preprocessing.py` satır `32` ve `584`):**
  - Fotoğrafın toplam alanına göre yaprağın kapladığı alan **`%1.0`'ın altındaysa** (`min_plant_area_ratio = 0.01`, `ChronoRoot` Petri plakalarında `%0.1`), `M01` o kare çiftini analize sokmayıp `ERR_INVALID_FRAME` koduyla şeffaf biçimde atlar.
- **Neden Koyduk?**
  1. **Yeni Çimlenen Bebek Fide (`KOMATSUNA` ilk 8 kare):** Tohum topraktan toplu iğne başı kadar yeni çıktığında `2 px` sınır aşındırması (`ADR-01`) yapınca içeride sağlıklı türev alacak piksel kalmaz; zorla ölçersek sadece kamera gürültüsünü ölçeriz. Fide `%1` büyüklüğü geçince kalan **`51` kare** kesintisiz işlenir.
  2. **Boş Saksı Koruması (`Q02`):** Hiç bitki çıkmamış boş saksıdaki ufak bir yeşil lekeyi yaprak sanıp uydurma büyüme üretmeyi engeller.
- **Bonus Canlı Kod Değişikliği Fırsatı:** Hoca canlı değişiklik isterse `src/m01/preprocessing.py` satır `32`'de `0.01 → 0.05` yapıp **`Analiz Et`**'e basarak atlanan küçük fide karelerinin anında arttığını canlı gösterebilirsin (sonra `0.01`'e geri al).

---

## 5. Kritik Soru: "`ChronoRoot 2.0 · Agar Fide (NIR)` Açıldığında Ekrandaki QR Kodlu Beyaz Kare Ne? Neden Boş Gibi?"

- **Ekranda Gerçekte Ne Var?**
  - Bu toprak saksısı değil, Arjantin CONICET laboratuvarının **`12×12 cm` şeffaf agar jeli dolu Petri kabı** (`3280×2464 px`) ve kamera normal renkli değil **arkadan kızılötesi aydınlatmalı siyah-beyaz `NIR`** kameradır.
  - Beyaz jelin ortasında **3 yatay sıra halinde** milimetrik (`2–3 mm`) yeni çimlenmiş *Arabidopsis* tohum filizleri ve incecik kökler var; dev kare küçük panele sığınca çıplak gözle minik gri noktalar gibi görünür (QR kodun sağ altındaki filizde yeşil maskeyi görebilirsin).
- **Bu Veri Seti Projemizde Neden Var?**
  - Görsel kuraklık demosu için değil, **4. Benchmark Grubu (`NIR` Modalite Sınavı)** olarak var: burada hiç yeşil renk yok ve arka plan koyu değil **bembeyaz parlak jel!** Senin `M01` ters-polarite kodun (`fg_ratio > 0.45` + yerel arka plan zarfı) olmasa tüm beyaz Petri kabını yaprak sanırdı; bu kod sayesinde jeli eliyor ve `0` çökmeyle (`Green %99.1`) geçiyor.
- **Sunum Kuralı:** Durup dururken ilk açma; yalnızca hoca *"Siyah-beyaz / kızılötesi (`NIR`) kamerada da çalışıyor mu?"* derse açıp anlat.

---

## 6. Kritik Soru: "`NC State Mısır` Çoğu Zaman Alarmda Ama Çürümemiş Duruyor — Sistem Ne Anladı da Alarm Veriyor?"

- **Bu Kusur Değil, Projemizin Ana Vaadi (`F04`: Çürümeden Önce Erken Tespit)!**
  - Bu mısır (`Trial 001 — p02_drought`), **1. günden itibaren suyu kesilmiş gerçek kuraklık mısırıdır**; yan saksıdaki `p03_control` ise her gün sulanır.
  - Mısır susuz kalınca hemen çürümez, hayatta kalmak için **gizlice büyüme hızına fren basar**. Sistemimiz (`Sinan'ın m03/stres.py` + `M01 NGB maskesi`) susuz mısırın günlük piksel büyümesini sulanan komşusuyla oranlar:
    - **1. Gün (`24. sa`):** Sulananın **`%98`'i** kadar büyüyor → **`Normal` (Alarm YOK, `Φ = 0.36`)**.
    - **2. Gün (`48. sa`):** Sulananın **`%65`'ine** düşüyor (`Φ = 3.88`).
    - **3. Gün (`71.5. sa`):** Sulananın **`%47`'sine** (yarısının altına!) çakılıyor (`Φ = 5.82`) → 2 gün üst üste eşik altı olduğu için **kalıcı `STRES ALARMI`** çalıyor!
    - **5. Gün:** Sulananın **`%23`'üne** (dörtte birine) düşüyor (`Φ = 6.60`), boy uzaması geri kalıyor (`0.47` vs `0.67 px/sa`).
    - **9. Gün:** Kızılötesi klorofil/renk indeksi ise ancak **9. günde** düşmeye başlıyor.
- **Hocaya Tek Cümlelik Cevap:**
  > *"Hocam zaten bitki çürüdükten sonra çiftçi de gözüyle görür; bizim amacımız çürümeden uyarmak. Bu `p02` mısırının suyu 1. gün kesilmiş, renk indeksi 9. güne kadar düşmüyor; ama sistemimiz 1. gün `%98` büyüdüğü için alarm vermeyip, 2. gün `%65`'e ve 3. gün `%47`'ye (yarısının altına) düştüğünü yakalayarak gözle görülür bozulmadan **tam 6 gün (`+144 saat`) önce** alarm veriyor."*

---

## 7. Kritik Soru: "Canlı Demoda Neden `NPEC Kinoa` İlk Açılmamalı? Hoca Menüden Tıklatırsa Ne Demeliyiz?"

- **Piksel Düzeyindeki Gerçek Kök Neden:**
  - Wageningen NPEC'in ham Kinoa görüntüleri hem çok karanlık (lineer pozlama) hem de kinoa yapraklarının üstündeki doğal mavimsi-gri tuz/mum tabakası (*farina*) nedeniyle bitki ortalaması **`RGB = [45.8, 48.4, 49.5]`** — yani **Mavi (`49.5`) > Yeşil (`48.4`)** çıkıyor!
  - `src/m01/preprocessing.py` satır `139`'daki sıfır-ayar klorofil bekçimiz (`G > 1.08 × B` ve `raw_ExG ≥ 14`), koyu gri plastiği yaprak sanmamak için bu koyu gri-mavi üst yaprakları eliyor ve yalnızca en alttaki parlak yeşil yaprakları maskeliyor (**`Pasto`'da `%3.9`, `Bastille`'de `%18.8`**).
- **Strateji:**
  1. Canlı GUI'de ilk olarak bitkinin **`%100`'ünü kusursuz maskeleyen 4 garanti seriyi** göster: **`KOMATSUNA 4B`**, **`Aberystwyth (RGB)`**, **`NC State Mısır (NGB)`** ve dış veri için **`Harici Fittonia (3.5 sa)`**.
  2. Hoca menüde görüp Kinoa'yı açtırırsa savunmaya geçme, bilimsel dürüstlükle tam puanı al:
     > *"Hocam çok doğru gözlem — NPEC Kinoa bizim hiç parametre değiştirmeden (zero-shot) sınadığımız dış veri setiydi. Laboratuvarın ham çekimi çok karanlık (`RGB ≈ [46, 48, 50]`) ve kinoa yaprağının doğal mavimsi mum tabakası yüzünden mavi kanal yeşilden yüksek çıkıyor. Dış veriye bakıp özel hile/eşik yazmadığımız için `M01` klorofil bekçimiz yalnızca parlak yeşil alt yaprakları kabul etti. Bu da sabit `RGB` yeşillik filtremizin aşırı düşük pozlamalı ve mumlu türlerdeki şeffaf sınırıdır; gelecek çalışmada pozlama/gama normalizasyonunun maskeleme öncesine alınmasıyla doğrudan çözülür."*
