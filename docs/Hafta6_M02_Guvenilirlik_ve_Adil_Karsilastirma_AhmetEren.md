# Hafta 6 – M02 Güvenilirlik Haritası ve Farnebäck / TV-L1 Adil Karşılaştırması (Ahmet Eren Aktaş)

Kapsam: Rapor Bölüm 8.2, 6–7. hafta ("Güvenilirlik haritası (ileri-geri kontrol),
Farnebäck/TV-L1 karşılaştırması"). Kilometre taşı sorusu: **"Yöntemler aynı veri ve
bilgisayarda adil karşılaştırılıyor mu?"**

Tek komut:
```powershell
.\.venv\Scripts\python.exe scripts/m02_compare_methods.py      # ~15 dk, outputs/m02/karsilastirma/
```

## 1. Eklenenler

| Ne | Dosya | Açıklama |
|---|---|---|
| `reliability_map(F, B, mode, boundary)` | `src/m02/flow.py` | Güven haritası C ∈ [0,1]. `binary`: eski 0/1 davranışı. `soft`: C = 2^(−(hata/eşik)²); hata = eşik iken C = 0,5, yani M03'ün "C ≥ 0,5 güvenilir" kuralı ikili haritayla **aynı noktaları** seçer, yalnızca sıralama sürekli olur. `boundary=True`: hareket sınırı testi (`motion_boundary`, Sundaram vd. 2010). |
| Motor seçenekleri | `src/m02/engines.py` | `FarnebackEngine/TVL1Engine(confidence_mode="soft", boundary_check=True)`. Varsayılan değişmedi (`binary`, sınır testi kapalı); MVP sonuçları etkilenmez. |
| Tip-1 örtüşme senaryosu | `src/m02/scenarios.py` | `make_overlap_pair`: başka bir yaprak bitkinin üstüne 8 px kayar. Kapanan noktalar (gerçeği bilinen "güvenilmez olması gereken" bölge) üretilir. |
| Yeni ölçütler | `src/m02/metrics.py` | Piksel diverjans hatası ve ortalama büyüme hızı hatası (M03 formülü, σ=2 yumuşatma), seyreltme eğrisi / AUSE, örtüşme yakalama ve yanlış alarm oranı. |
| Adil karşılaştırma koşucusu | `src/m02/compare.py`, `scripts/m02_compare_methods.py` | Aşağıdaki kurallar. |
| Testler | `tests/test_m02_week6.py` | 9 test (toplam ekip: 97/97, 8 Aralık `main` ile). |

## 2. Adillik kuralları (neden "adil"?)

1. **Aynı veri:** 8 yapılandırmanın hepsi aynı 48 çifti görür. Çiftler ayarda hiç kullanılmamış tohumlardan (9000+) üretildi; ayar 100–102, senaryo geliştirme 5000+ tohumlarındaydı.
2. **Aynı bilgisayar ve koşul:** Tek süreç, OpenCV iş parçacığı sayısı sabit (1). Ölçümden önce ısınma koşusu yapılır. Her çiftte yapılandırma sırası karıştırılır, böylece ilk ya da son çalışan avantaj kazanmaz. Bilgisayar bilgisi `machine.json`'a yazılır.
3. **Aynı bileşen hakkı:** Eskiden "TV-L1 + norm + parlama + hizalama" ile "çıplak Farnebäck" karşılaştırılıyordu. Artık her bileşen iki yönteme de verilir (merdiven: ham → +norm → +parlama → tam), böylece farkın yöntemden mi bileşenden mi geldiği ayrılır.
4. **Aynı ölçüm kodu**, ve **eşleştirilmiş istatistik:** aynı çiftler üzerinde Wilcoxon işaretli sıra testi, bootstrap %95 güven aralığı, Holm düzeltmesi.

## 3. Sonuçlar (48 yapay çift, gerçek akış biliniyor)

Bilgisayar: Linux x86_64, 2 çekirdek, OpenCV 5.0.0, 1 iş parçacığı, 320×320 kare. Ham çıktı:
`outputs/m02/karsilastirma/summary.md`.

### 3.1 Genel tablo (ortalama; parantez içinde ortanca)

| Yapılandırma | EPE px (≤ 1,25) | Büyüme hatası % | Ort. büyüme hızı hatası % | Güvenilir oran | İleri akış süresi ort / p95 sn |
|---|---|---|---|---|---|
| Farnebäck ham (EXP-0) | 0,902 | 27,9 (14,3) | 32,2 (12,4) | 0,908 | 0,025 / 0,037 |
| Farnebäck tam | 0,562 | 14,8 (11,4) | 24,4 (9,6) | 0,902 | 0,055 / 0,071 |
| TV-L1 ham | 2,185 | 59,1 (21,1) | 182,8 (21,4) | 0,777 | 2,694 / 4,424 |
| TV-L1 +norm | 1,404 | 26,9 (17,3) | 48,4 (34,1) | 0,827 | 2,193 / 3,444 |
| TV-L1 tam | **0,419** | **13,8 (10,8)** | 27,3 (16,8) | 0,916 | 0,953 / 1,144 |

Senaryo hedefini (EPE ≤ 1,25 px, 9 senaryo) geçen: Farnebäck ham 7/9, Farnebäck tam 9/9, TV-L1 ham 5/9, TV-L1 tam 9/9.

### 3.2 Eşleştirilmiş test: TV-L1 − Farnebäck, aynı bileşenlerle (negatif = TV-L1 daha iyi)

| Ölçüt | Basamak | Ortalama fark | %95 GA | p (Holm) |
|---|---|---|---|---|
| EPE (px) | ham | +1,283 | [+0,547, +2,116] | 0,251 |
| EPE (px) | +norm | +0,626 | [+0,248, +1,086] | 0,0024 |
| EPE (px) | tam | **−0,144** | [−0,249, −0,057] | **0,00044** |
| Büyüme hatası (%) | tam | −0,995 | [−3,235, +1,175] | 0,279 |
| Ort. büyüme hızı hatası (%) | tam | +2,857 | [−3,584, +8,641] | 0,026 |
| Piksel diverjans hatası (%) | tam | −17,65 | [−29,61, −5,22] | 0,0076 |

### 3.3 Yorum (dürüst okuma)

- **TV-L1 tek başına Farnebäck'ten iyi değil.** Bileşenler olmadan ya da yalnızca normalizasyonla TV-L1 daha kötü. Örneğin ışık değişiminde ham TV-L1 8,48 px hata veriyor, büyük harekette 3,62 px. TV-L1'in üstünlüğü ancak tam yapılandırmada, kaba hizalama ile birlikte ortaya çıkıyor: EPE'de 0,14 px daha iyi, piksel diverjansında %18 daha iyi, ikisi de anlamlı.
- **Bileşenler Farnebäck'e de yarıyor.** Farnebäck EPE'si 0,90'dan 0,56 px'e iniyor. Yani önceki haftalarda görülen farkın bir kısmı yöntemden değil bileşenlerden geliyordu. Bu adil karşılaştırmanın asıl bulgusu.
- **M03'ün raporladığı tek sayı (ortalama büyüme hızı) için iki "tam" yapılandırma arasında net bir kazanan yok.** Ortalama farkın güven aralığı sıfırı içeriyor; ortancada ise Farnebäck biraz daha iyi (%9,6 / %16,8). Sıra testi (Wilcoxon) TV-L1 aleyhine küçük bir fark buluyor (p = 0,026). Piksel düzeyinde TV-L1 daha doğru, ama ortalama alınınca bu fark kayboluyor.
- **Süre:** TV-L1 tam p95 = 1,14 sn ≤ 2 sn (Q01), Farnebäck ~17 kat hızlı (0,055 sn). Ham TV-L1 hedefi aşıyor (p95 = 4,4 sn).
- **Kısıt:** Sonuçlar yapay veriden. Gerçek yaprakta Ahmed'in koşuları TV-L1 lehine çok daha net: Aberystwyth test bölmesinde (21 yaprak) diverjans hatası TV-L1 %2,02 [1,47–2,77], Farnebäck %21,55 [18,66–24,34] (`docs/Hafta6_Alternatif_Akis_R03_ve_Kuraklik_Stres_Hatti.md`). Bu iki çalışma birbirini tamamlıyor: Ahmed'inki gerçek veride hazır yapılandırmaları, buradaki ise yapay veride bileşenleri tek tek karşılaştırıyor. Yapay verideki ortalama büyüme hızı hataları (%10–30) daha yüksek, çünkü burada büyüme düzgün değil (`nonuniform`) ve senaryolar zorlaştırılmış.

### 3.4 Güvenilirlik haritası ("tam" yapılandırmalar)

| Yöntem | Güven türü | Güvenilir oran | EPE güvenilir / güvenilmez | AUSE (küçük = iyi) | Örtüşme yakalama | Yanlış alarm |
|---|---|---|---|---|---|---|
| Farnebäck | ikili | 0,902 | 0,380 / 1,462 | 0,230 | 0,65 | 0,115 |
| Farnebäck | sürekli | 0,902 | 0,380 / 1,462 | 0,143 | 0,65 | 0,115 |
| Farnebäck | ikili + sınır | 0,514 | 0,256 / 0,972 | 0,187 | 0,83 | 0,347 |
| TV-L1 | ikili | 0,916 | 0,301 / 1,046 | 0,152 | 0,89 | 0,211 |
| TV-L1 | sürekli | 0,916 | 0,301 / 1,046 | **0,098** | 0,89 | 0,211 |
| TV-L1 | ikili + sınır | 0,722 | 0,256 / 0,611 | 0,143 | 0,99 | 0,415 |

- **Harita işe yarıyor:** güvenmez işaretlenen noktaların hatası, güvenilir olanların 3,5–4 katı. TV-L1'de üst üste binen (kapanan) yaprak noktalarının %89'u yakalanıyor.
- **Sürekli güven hatalı noktaları daha iyi sıralıyor:** AUSE TV-L1'de 0,152'den 0,098'e, Farnebäck'te 0,230'dan 0,143'e iniyor (yaklaşık %35–38 daha iyi). Güvenilir nokta kümesi aynı kaldığı için M03'ün "düşük güven" kararı değişmiyor.
- **Hareket sınırı testi varsayılan olmamalı.** Örtüşme yakalamayı %99'a çıkarıyor ama yanlış alarmı ikiye katlıyor. Farnebäck'te güvenilir oranı 0,51'e düşürüyor, bu da M03'ün %50 "düşük güven" sınırına dayanıyor. Bu yüzden yalnızca isteğe bağlı bir seçenek.

## 3.5 Yerel makinede tekrar (16 Aralık)

Aynı komut (`scripts/m02_compare_methods.py`, 1 iş parçacığı) Ahmet Eren'in bilgisayarında da
koşturuldu: Windows 11, Intel 13. nesil (20 mantıksal çekirdek), Python 3.14.6, OpenCV 5.1.0.

- **Tekrarlanabilirlik:** EPE 8 yapılandırmanın hepsinde bulutla 3 basamağa kadar aynı; büyüme
  hatalarında fark en fazla 0,1 puan (OpenCV 5.0 → 5.1).
- **Süre (ileri akış, 320×320):**

| Yapılandırma | Yerel ort / p95 sn | Bulut ort / p95 sn |
|---|---|---|
| TV-L1 tam | 0,60 / 1,21 | 0,95 / 1,14 |
| TV-L1 ham | 1,51 / 5,00 | 2,69 / 4,42 |
| Farnebäck tam | 0,06 / 0,13 | 0,06 / 0,07 |

TV-L1 tam, Q01'i (≤ 2 sn) yerelde de geçiyor. Ortalama ~1,6 kat hızlı ama p95 bulutla aynı
düzeyde; işlemcinin karışık (performans/verimlilik) çekirdekleri olası bir sebep, ölçülmedi.

## 4. Öneri ve 7. hafta

- **Öneri:** `confidence_mode="soft"` M03'ün ağırlıklı (WLS) hesabı için daha uygun. Varsayılanı değiştirmeden önce Ahmed ve Sinan'la konuşulmalı, çünkü MVP ve T-VER-01 sayıları değişebilir.
- **7. hafta:**
  1. Örtüşme senaryosunda ortalama büyüme hızı hatası iki yöntemde de çok yüksek (%84–106), çünkü üstteki yaprağın kayması büyümeye karışıyor. M03'ün yalnızca güvenilir noktalarla hesaplanan büyüme hızının bunu ne kadar düzelttiği ölçülecek.
  2. Bileşen merdiveni gerçek yapraklarda da koşturulacak (Ahmed'in 6. hafta hattındaki Aberystwyth test bölmesiyle, aynı tohum ve bölme).
  3. Süreler kullanıcı bilgisayarında da ölçülecek.

## 5. Haftalık 4 soru (Bölüm 8.3)

1. **Çözülen problem:** Yöntem karşılaştırmasının adil olmaması. Bileşenler yalnızca TV-L1'e veriliyordu ve süre ile veri koşulları sabit değildi.
2. **Tasarım kararı:** Bileşen merdiveni (her bileşen iki yönteme de), ayarda görülmemiş tohumlar, sabit iş parçacığı, karışık sıra, eşleştirilmiş test. Güven haritası için C = 2^(−(hata/eşik)²) seçildi, böylece M03 kuralı bozulmadan sıralama iyileşti.
3. **Kanıt:** `tests/test_m02_week6.py` (9 test), ekip toplamı 97/97; karşılaştırma tablosu yukarıda, ham veri `outputs/m02/karsilastirma/`.
4. **Risk / B-planı:** Yapay veride iki "tam" yöntem ortalama büyüme hızında ayrışmıyor; gerçek veride sonuç farklı olabilir. B-planı: Farnebäck tam yapılandırma, ~17 kat hızlı bir yedek olarak hatta tutulur (`FarnebackEngine(prep="norm", deglare=True, prealign=True)`).
