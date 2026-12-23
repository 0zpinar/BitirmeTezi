# Hafta 8 – Bileşen Deneyi (Rapor Tablo 6.2: EXP-0, ABL-1..3) (Ahmet Eren Aktaş)

Rapor 8.1'deki ikinci görevim: "Deneyler: yöntem karşılaştırması, **bileşen deneyi (EXP-0,
ABL-1..3)**, farklı veri setlerinde deneme, sonuç tabloları". Yöntem karşılaştırması 6. haftada
yapıldı (`docs/Hafta6_M02_Guvenilirlik_ve_Adil_Karsilastirma_AhmetEren.md`). Bu belge bileşen deneyini
anlatıyor.

Tek komut:

```
python scripts/m02_bilesen_deneyi.py            # tam deney
python scripts/m02_bilesen_deneyi.py --quick    # hızlı deneme
```

Kod: `src/m02/ablation.py`, testler: `tests/test_m02_week8.py`. Çıktılar `outputs/m02/bilesen_deneyi/`
klasörüne yazılır: `summary.md`, `per_pair.csv`, `stats.csv`, `failures.csv`, `alarms.csv`.

## 1. Deney düzeni

**Her satır M01 → M02 → M03 zincirinin tamamıyla ölçüldü.** Kullanılan kod projenin gerçek
kodu: M01'in toprak nötrlemesi, M02 motorları (`FarnebackEngine`, `TVL1Engine`) ve M03
analizörü (`KinematicAnalyzer`). Veri yapay; her pikselin gerçek kayması ve gerçek büyümesi
biliniyor. Böylece sonuç doğrudan F03 ile karşılaştırılabiliyor: M03'ün verdiği büyüme hızı
gerçeğe göre yüzde kaç hatalı (hedef ≤ %5).

Rapordaki anahtarların koddaki karşılığı:

| Rapordaki anahtar | Koddaki karşılığı |
|---|---|
| Toprak maskesi | M01 `neutralize_background_for_flow`: toprak dokusu akıştan önce nötrlenir |
| Işık dengeleme | M02 `prep="norm"`: yerel kontrast normalizasyonu |
| Örtüşme maskesi | M02 ileri-geri tutarlılık güven haritası; M03 güvenilmez noktaları kullanmaz |

Satırlar iki blokta:

- **A) Rapor satırları, Tablo 6.2 ile birebir.** Tablodaki dört sütun dışındaki her şey kapalı.
- **B) M02'nin bugünkü tam hali (TAM) ve tek bileşen çıkarma.** TAM = ABL-3 + kaba-ince hizalama
  (Hafta 3) + parlama giderme (Hafta 3) + toprak takası (Hafta 7). Her "TAM − X" satırı yalnızca X'i
  kapatır. Böylece raporun istediği gibi her bileşen, diğer her şey sabitken ayrı ayrı ölçülüyor.

Test kümesi: 48 çift, 6 senaryo (temel, genel ışık değişimi, gölge, parlama, büyük hareket,
yaprak örtüşmesi). Tohumlar 20000'den başlıyor; bunlar hiçbir ayarda kullanılmadı. Kurallar
6. haftadaki gibi:
- tüm satırlar aynı çiftleri görür;
- tek iş parçacığı, ısınma koşusu;
- satır sırası her çiftte karıştırılır;
- istatistik: eşleştirilmiş Wilcoxon testi + bootstrap %95 güven aralığı (Holm düzeltmesi).

Örtüşme senaryosunda üstteki yaprak komşu saksıdaki bitkiye ait. M01'in bu bitki için verdiği
maske o yaprağı içermiyor, ama onun altında kalan yaprak noktaları maskede kalıyor. Bu
noktalarda akış doğru olamaz; örtüşme maskesinin onları ayıklaması bekleniyor.

M03 sürümü: Sinan'ın PR #11'i (maskeli yumuşatma) dahil edildi. Betik, kullandığı M03'te bu
özelliğin olup olmadığını özetin başına yazar.

## 2. Sonuçlar: rapor satırları (bulut, 2 çekirdek, 1 iş parçacığı)

| Deney | Yöntem | Toprak m. | Işık d. | Örtüşme m. | Büyüme hızı hatası % (ort. / ortanca) | F03'ü geçen | Örtüşmede hatalı nokta kullanımı | EPE px | Süre ort / p95 sn |
|---|---|---|---|---|---|---|---|---|---|
| EXP-0 | Farnebäck | Kapalı | Kapalı | Kapalı | 29,3 / 29,2 | 0/48 | %100 | 0,99 | 0,02 / 0,02 |
| ABL-1 | TV-L1 | Açık | Kapalı | Kapalı | 107,2 / 20,1 | 1/48 | %100 | 2,61 | 2,12 / 8,35 |
| ABL-2 | TV-L1 | Açık | Açık | Kapalı | 18,7 / 12,5 | 8/48 | %100 | 1,77 | 2,15 / 8,45 |
| ABL-3 | TV-L1 | Açık | Açık | Açık | 16,2 / 9,7 | 8/48 | %11 | 1,77 | 4,13 / 13,27 |

Raporun "ne ölçülecek" sütununa cevaplar:
- **ABL-1, topraktan gelen sahte büyüme:** Toprak maskesi tek başına yeterli olmuyor. Işık
  dengelemesi olmayan TV-L1, ışık değişen çiftlerde bozuluyor: genel ışık değişiminde ortalama
  hata %617. Bu yüzden ortalama yükseliyor; ortanca ise %29'dan %20'ye iniyor. Fark anlamlı
  değil (p = 0,63).
- **ABL-2, gölge/ışık değişiminde hata düşüşü:** En büyük ve anlamlı kazanç bu adımda. Hata
  %107'den %18,7'ye iniyor (p = 0,001); genel ışık değişiminde %617'den %7,5'e.
- **ABL-3, örtüşen yaprak sınırlarında hatalı değerler:** Altta kalan noktaların M03'e girme oranı
  %100'den %11'e iniyor. Büyüme hatası %18,7'den %16,2'ye iniyor (p = 0,03).
- **ABL-3, erken tespit:** Bölüm 5'te.
- **Süre:** Kaba-ince hizalama olmadan TV-L1 tüm görüntüde çok katmanlı çalışıyor. Örtüşme
  maskesi ikinci (geri) akışı da gerektirdiği için ABL-3'te p95 13 sn; Q01 (≤ 2 sn) tutmuyor.

## 3. Sonuçlar: M02'nin tam hali ve tek bileşen çıkarma

| Satır | Büyüme hızı hatası % (ort. / ortanca) | F03'ü geçen | Fark (çıkarınca), puan [%95 GA] | p (Holm) | EPE px | Süre ort / p95 sn |
|---|---|---|---|---|---|---|
| **TAM** | **11,4 / 5,6** | **22/48** | — | — | 0,39 | 1,21 / 1,42 |
| − toprak maskesi | 12,7 / 9,3 | 16/48 | +1,3 [−2,9, +5,1] | 0,096 | 0,32 | 0,91 / 1,16 |
| − ışık dengeleme | 51,9 / 11,3 | 19/48 | +40,5 [+8,4, +78,2] | 0,92 | 1,14 | 0,88 / 1,21 |
| − örtüşme maskesi | 12,1 / 5,5 | 23/48 | +0,7 [−0,8, +2,1] | 0,31 | 0,39 | 0,59 / 0,71 |
| − kaba-ince | 16,1 / 9,7 | 8/48 | **+4,7 [+1,7, +8,1]** | **0,014** | 1,66 | 3,93 / 13,34 |
| − parlama giderme | 11,3 / 5,6 | 22/48 | −0,0 [−0,6, +0,4] | 0,92 | 0,46 | 1,21 / 1,38 |
| − toprak takası | 13,1 / 7,5 | 18/48 | **+1,8 [+0,7, +2,8]** | **0,006** | 0,39 | 1,04 / 1,30 |
| TAM, Farnebäck ile | 13,4 / 11,3 | 14/48 | **+2,0 [−1,5, +5,3]** | **0,014** | 0,38 | 0,12 / 0,13 |

Senaryo bazında ortalama büyüme hızı hatası (%):

| Senaryo | EXP-0 | ABL-3 | TAM | − toprak m. | − ışık d. | − örtüşme m. | − kaba-ince | − toprak takası | TAM Farnebäck |
|---|---|---|---|---|---|---|---|---|---|
| temel | 33,5 | 7,2 | **3,9** | 13,3 | 7,7 | 3,9 | 7,2 | 7,7 | 14,9 |
| genel ışık değişimi | 29,0 | 7,5 | **3,8** | 11,3 | 346,2 | 3,8 | 7,5 | 7,3 | 13,1 |
| büyük hareket | 18,2 | 18,5 | **1,8** | 2,0 | 1,3 | 1,8 | 18,5 | 2,9 | 1,7 |
| gölge | 30,2 | 26,7 | 22,9 | **8,2** | 21,3 | 16,1 | 26,7 | 24,6 | 12,2 |
| parlama | 31,8 | 28,6 | 29,3 | 13,9 | **11,2** | 37,0 | 28,1 | 30,3 | 28,2 |
| örtüşme | 39,7 | **14,9** | 23,4 | 37,5 | 18,0 | 28,2 | 14,9 | 21,6 | 20,2 |

Yorum:
1. **TAM, rapor satırlarının hepsinden iyi:** ortalama %11,4, ortanca %5,6, 48 çiftin 22'si F03'ü
   geçiyor. Temel, genel ışık değişimi ve büyük hareket senaryolarında ortalama hata %1,8–3,9;
   bunlar F03 içinde. Süre p95 1,42 sn, Q01 içinde.
2. **Anlamlı katkısı olan bileşenler:**
   - kaba-ince hizalama (+4,7 puan; büyük harekette %18,5 → %1,8; süreyi de 3,9 sn'den 1,2 sn'ye indiriyor);
   - toprak takası (+1,8 puan);
   - TV-L1'in Farnebäck'e üstünlüğü (+2,0 puan).
3. **Işık dengeleme:** Ortalamada en büyük katkı bu (+40 puan), çünkü ışık değişiminde onsuz akış
   çöküyor (%346). Ama gölgede ve parlamada **ters** etki yapıyor; onsuz parlama hatası %29'dan
   %11'e iniyor. Bu yüzden Wilcoxon testi anlamlı çıkmıyor (p = 0,92).
4. **Örtüşme maskesi:** Hatalı noktaların %82'sini ayıklıyor. Ama TAM'da büyüme hatasına katkısı
   küçük (+0,7 puan). Neden: sahte küçülme yalnız kapanan noktalarda değil, onların çevresindeki
   ~15 px'lik bantta da var (düzenlileştirme hatayı yayıyor) ve bu bant ileri-geri kontrolden geçiyor.
   6. haftadaki hareket sınırı testini de denedim; bu bandı ayıklamadı, sadece iyi noktaları da attı.
5. **Parlama giderme bu senaryoda etkisiz** (−0,0 puan). Olası neden: yapay parlama lekelerinin
   yumuşak kenarı eşiğin (V ≥ 230) altında kalıyor ve doldurulmuyor.

## 4. Başarısız örnekler ve nedenleri (TAM, gizlenmeden)

48 çiftin 26'sında TAM F03'ü geçemedi. Liste: `outputs/m02/bilesen_deneyi/failures.csv`.
Senaryolara göre:

| Senaryo | Geçemeyen | Neden (tanı) |
|---|---|---|
| temel | 4/12 | Hepsi eksik ölçüm (−5 … −15%) ve hepsi yavaş büyüyen (ölçek 1,02) çiftler: küçük mutlak hata büyük yüzdeye dönüşüyor. Yaprak kenarındaki 6 px'lik bantta akış hâlâ %13 eksik |
| genel ışık değişimi | 3/6 | Temel ile aynı (2'si eksik, 1'i sınırda +5,3%) |
| gölge | 6/6 | 5'i **fazla** ölçüm (+7,5 … +54%), 1'i eksik. Ölçülen: toprak maskesi kapatılınca hata %23 → %8. Olası neden: M01'in toprak nötrlemesi her karede toprağı o karenin yaprak ortalama rengine boyuyor; gölgeli karede bu renk farklı olduğu için yaprak kenarında iki karede farklı bir sınır oluşuyor |
| parlama | 6/6 | Eksik ölçüm (−18 … −54%). Ölçülen: parlama giderme etkisiz, ışık dengeleme kapatılınca hata %29 → %11. Olası neden: lekelerin yumuşak kenarı parlama eşiğinin altında kalıp doldurulmuyor, yerel kontrast normalizasyonu da bu kenarları büyütüyor |
| büyük hareket | 1/12 | Sınırda (+5,8%) |
| örtüşme | 6/6 | Eksik ölçüm (−10 … −55%). (1) Kapanan bölgenin çevresindeki sahte küçülme bandı. (2) **Kaba-ince hizalama maskelerden afin dönüşüm kestiriyor;** kare2'de yaprağın bir kısmı kapandığı için maske küçülüyor ve hizalama bunu "küçülme" sanıyor. Kaba-ince kapatılınca örtüşmede hata %23 → %15 |

Bunlar 9. haftada M02'de düzeltilecek üç somut hedef: gölgede toprak nötrlemesi, parlama
lekelerinin kenarı, örtüşmede maske tabanlı hizalama.

## 5. Erken tespit (ABL-3'ün son sütunu)

8 set: her sette bir kuraklıktaki bitki ve iki sulanan kontrol bitkisi, 9 gün. Kuraklıktaki
bitkinin büyümesi 3. günden sonra her gün biraz daha yavaşlıyor. Her gün ışık koşulu değişiyor
(yok / ±%15 parlaklık / gölge); aynı odadaki tüm bitkiler o gün aynı ışığı görüyor.

Alarm için Sinan'ın `stres_alarmi` fonksiyonu kullanıldı (eşik %15, 2 gün üst üste), her satırın
M03'ten ölçtüğü günlük büyüme hızlarıyla. Ölçütler:
- **Gecikme:** gerçek büyüme hızlarıyla verilecek alarma göre kaç gün geç kalındığı.
- **Yanlış alarm:** iki kontrol bitkisi karşılaştırıldığında alarm verilen setler.

| Satır | Alarm | Ort. gecikme (gün) | En iyi ölçümden önce | Kaçırılan | Yanlış alarm |
|---|---|---|---|---|---|
| Gerçek akış | 8/8 | 0 | 0 | 0 | 1/8 |
| EXP-0 | 8/8 | −0,25 | 2 | 0 | 2/8 |
| ABL-1 | 7/8 | −0,57 | 2 | 1 | 4/8 |
| ABL-2 | 8/8 | −0,12 | 3 | 0 | 1/8 |
| ABL-3 | 8/8 | 0,00 | 3 | 0 | 1/8 |
| TAM | 8/8 | −0,25 | 3 | 0 | 1/8 |
| TAM − ışık dengeleme | 8/8 | +0,12 | 2 | 0 | 2/8 |
| TAM − örtüşme maskesi | 8/8 | −0,38 | 3 | 0 | 1/8 |

Yorum:
- Işık dengeleme olmayan satırlar (EXP-0, ABL-1, TAM − ışık dengeleme) daha çok yanlış alarm
  veriyor. ABL-1 bir kuraklığı kaçırıyor ve 8 setin 4'ünde yanlış alarm veriyor.
- Işık dengelemeli satırlar gerçek akış kadar iyi: kaçırma yok, 8'de 1 yanlış alarm. Bu tek yanlış
  alarm, gerçek akışta da var; düzgün olmayan büyümenin günden güne doğal değişkenliğinden geliyor.
- Alarm iki bitkinin **oranına** bakıyor. Bu yüzden iki bitkide ortak olan eksik ölçüm alarmı
  bozmuyor; büyüme hatası %11 olan TAM bile gerçek akış kadar erken alarm veriyor.
- "En iyi ölçümden önce alarm", büyüme gerçekte eşiğin altına inmeden ölçüm hatasıyla verilen
  alarm demek. Erken görünse de şansa bağlı.
- Renk alarmına göre erken tespit süresi ve F1, gerçek veride Sinan'ın görevi. Bu deney yalnızca
  bileşenlerin alarma etkisini gösteriyor.

## 6. Diğer çalışmalarla ilişki

- `docs/Hafta8_Ablasyon_Hata_Analizi_ve_Masaustu_Arayuz_Raporu.md` aynı tabloyu kendi ölçüm
  düzeniyle ve gerçek yaprak dokusuyla veriyor. Bu çalışma ise zincirin tamamını, M02'nin gerçek
  koduyla ve bilinen cevapla ölçüyor. İkisi birbirini tamamlıyor: gerçek yaprak (Ahmed) ve
  bilinen cevaplı yapay veri (bu çalışma).
- 6. haftanın yöntem karşılaştırması yalnızca M02'nin kayma hatasına bakıyordu. Bu deney M03'ün
  büyüme hızına bakıyor; bu yüzden toprak nötrlemesi ve toprak takası gibi kayma hatasını az
  etkileyip büyümeyi çok etkileyen bileşenler burada görünüyor.

## 7. Sınırlar

- Veri yapay. Gerçek veride tekrar "farklı veri setlerinde deneme" adımında yapılacak
  (KOMATSUNA, Aberystwyth; gerçek cevap olmadığı için cevap gerektirmeyen ölçütlerle).
- F03 yüzde hata olduğu için yavaş büyüyen bitkide (ölçek 1,02, büyüme hızı ~0,04) küçük mutlak
  hatalar büyük yüzdeye dönüşüyor.
- Yukarıdaki sonuçlar bulutta, 2 çekirdekli makinede ölçüldü. Yerel tekrar Bölüm 8'de.

## 8. Yerel bilgisayarda tekrar (21 Aralık)

Komut: `python scripts/m02_sonuc_tablolari.py` (bileşen deneyini de baştan koşturdu).
Bilgisayar: Windows 11, Intel 13. nesil (20 mantıksal çekirdek), Python 3.14.6, OpenCV 5.1.0,
1 iş parçacığı.

Bu koşu main'deki M03 ile yapıldı; PR #11'in maskeli yumuşatması henüz main'de değildi. Akış
aynı: EPE iki koşu arasında en fazla 0,03 px farklı. Büyüme hızı ise M03'ün yumuşatmasına bağlı
olduğu için farklı çıktı. PR #11 birleşince aynı komut bulut sonuçlarını verir.

| Satır | Büyüme hızı hatası % (ort. / ortanca) | F03'ü geçen | M02 süresi ort / p95 sn |
|---|---|---|---|
| EXP-0 | 31,1 / 31,1 | 0/48 | 0,03 / 0,07 |
| ABL-1 | 109,1 / 24,6 | 0/48 | 1,13 / 3,12 |
| ABL-2 | 23,7 / 17,1 | 6/48 | 1,71 / 4,70 |
| ABL-3 | 20,3 / 15,8 | 5/48 | 2,96 / 7,70 |
| TAM | 13,5 / 4,8 | 25/48 | 1,03 / 3,43 |
| TAM (Farnebäck) | 18,2 / 17,3 | 7/48 | 0,20 / 0,68 |

- Satırların sırası bulutla aynı: TAM en iyi, ışık dengelemesiz TV-L1 (ABL-1) en kötü.
- Erken tespit serisinde 64 alarm gününden 8'i değişti, yanlış alarmların hiçbiri değişmedi. Kaçırma ve yanlış
  alarm sayıları bulutla aynı: ışık dengelemeli satırlarda kaçırma yok ve 8'de 1 yanlış alarm, ABL-1'de
  1 kaçırma ve 4/8 yanlış alarm.
- **Süre:** TAM'ın ortalaması bulutla benzer (1,03 sn), ama p95 3,43 sn çıktı ve Q01'i (≤ 2 sn) aştı.
  Bilgisayar koşu sırasında başka işler için de kullanılıyordu; EXP-0'ın süresi bile bulutun 3 katı
  (0,07 / 0,02 sn). 6. haftadaki boş bilgisayar ölçümünde TV-L1 tam p95 1,21 sn idi. Q01 için boş
  bilgisayarda tekrar ölçülmeli.

## 9. Haftalık 4 soru (Bölüm 8.4) – Hafta 8

1. **Çözülen problem:** Rapor Tablo 6.2'nin bileşen deneyi. Her bileşenin katkısı zincirin
   tamamıyla ve bilinen cevapla ölçüldü.
2. **Karar:** Rapor satırları birebir korundu. M02'nin sonradan eklenen bileşenleri için ayrı bir
   "tam sistemden tek bileşen çıkarma" bloğu eklendi; böylece rapor satırları değiştirilmeden her
   bileşen ayrı ölçülebildi. Ortalama yerine senaryo bazında da raporlandı, çünkü bazı
   bileşenler bir senaryoda yararlı, başka birinde zararlı.
3. **Kanıt:** `tests/test_m02_week8.py` (10 test). 48 çiftte eşleştirilmiş Wilcoxon + Holm.
   TAM ortanca %5,6. Anlamlı katkılar: kaba-ince, toprak takası ve TV-L1.
4. **Risk:** Sonuçlar yapay veriden. B-planı: KOMATSUNA'da gerçek veri denemesi (Hafta 9).
