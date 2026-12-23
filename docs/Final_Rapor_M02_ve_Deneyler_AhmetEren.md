# M02 Hareket Ölçümü (Optik Akış) ve Deneyler: Final Raporu İçin Özet (Ahmet Eren Aktaş)

Bu doküman birleştirilmiş final teknik raporundaki kendi bölümlerim için hazırlandı. Rapor
8.1'e göre görevlerim:
- **M02 hareket ölçümü** (birinci görev);
- **deneyler** (ikinci görev): yöntem karşılaştırması, bileşen deneyi (EXP-0, ABL-1..3), farklı
  veri setlerinde deneme ve sonuç tabloları;
- **M03 doğruluk testleri** (çapraz test).

Ayrıntılar haftalık belgelerde (`docs/Hafta*_AhmetEren.md`), kodlar `src/m02/` altında.
Tüm sonuç tabloları tek komutla yeniden üretilir:

```
python scripts/m02_sonuc_tablolari.py      # -> outputs/m02/sonuc_tablolari/M02_Sonuc_Tablolari.md
```

## 1. M02'nin görevi

M01'in verdiği iki ardışık karede (ışığı dengelenmiş görüntü ve yaprak maskesi) yaprağın her
noktasının ne kadar kaydığını ölçmek: ok haritası F(x) = (u, v) [piksel]. Ayrıca her nokta için
ölçüme ne kadar güvenilebileceğini veren bir güven haritası üretmek. M03 bu ok haritasının
türevinden büyüme hızını (diverjans) hesaplar. Bu yüzden M02'nin hatası doğrudan büyüme hatasına
dönüşür.

Sözleşme: `M01Output → M02Output` (kayma, hız = kayma/Δt, güven haritası). Toprak pikselinde
akış 0 (ADR-01). Kod: `src/m02/engines.py` (`TVL1Engine`, `FarnebackEngine`) ve sözleşmesiz tek
giriş noktası `measure_motion` (`src/m02/flow.py`).

## 2. Yöntem (önerilen yapılandırma, "TAM")

| Adım | Ne yapılıyor | Neden / kanıt | Hafta |
|---|---|---|---|
| Akış yöntemi | TV-L1 (OpenCV `optflow`, λ = 0,5) | Kenarları koruyor; adil karşılaştırmada tam yapılandırmayla Farnebäck'ten anlamlı derecede iyi (EPE 0,42 / 0,56 px, p = 0,0004) | 2, 6 |
| Işık dengeleme | Yerel kontrast normalizasyonu (σ = 12) | TV-L1 parlaklık değişimine çok duyarlı: ışık değişiminde hata 8,7 → 0,16 px | 3 |
| Parlama giderme | V ≥ 230 ve S ≤ 60 pikseller çevresinden doldurulur (Tip-4) | Islak yapraktaki yansıma bilgiyi yok ediyor | 3 |
| Kaba-ince hizalama | Maskelerden afin A, sonra artık akış: F(x) = A(x + r(x)) − x | Büyük harekette (Tip-3) hata 2,3–3,7 → 0,27 px; ayrıca TV-L1'i ~5 kat hızlandırıyor | 3 |
| Toprak takası | Hizalanmış kare2'de toprağa kare1'in (ışığı uydurulmuş) kendi toprağı konur | Hizalama durağan toprağı da çekiyor ve yaprak kenarında büyüme eksik çıkıyordu; büyüme hatası 11,5 → 6,7% | 7 |
| Güven haritası | İleri-geri tutarlılık: hata < 0,5 + 0,05·|akış| ise güvenilir; isteğe bağlı sürekli (0–1) güven | Üst üste binen yaprakta kapanan noktaların %89'unu yakalıyor | 2, 6 |
| Kare aralığı | `select_frame_step`: yapraktaki hareket 1–4 px olacak şekilde (ADR-02) | 1 px altında büyüme gürültüde kayboluyor, 4 px üstünde akış bozuluyor | 5 |

## 3. Doğrulama yöntemi

Gerçek fotoğrafta her pikselin gerçek hareketi bilinmez. Bu yüzden iki yol kullanıldı:

1. **Cevabı bilinen yapay veri** (`src/m02/synth.py`, `procedural.py`, `scenarios.py`). Yaprak
   bilinen biçimde büyütülür: düzgün ya da bölgesel büyüme, dönme, kamera titremesi, ışık, gölge,
   parlama, bulanıklık, gürültü, örtüşen yaprak. Böylece her pikselin gerçek kayması ve gerçek
   diverjansı kaydedilir. Ayar yalnızca geliştirme tohumlarında yapıldı; her deney, ayarda hiç
   kullanılmamış tohumlarla ölçüldü.
2. **Gerçek veri**, cevap gerektirmeyen ölçütlerle (Bölüm 6).

## 4. Yöntem karşılaştırması (Hafta 6; 48 çift, 1 iş parçacığı)

Her bileşen her iki yönteme de ayrı ayrı verildi. Böylece fark yöntemden mi bileşenden mi geliyor
ayrılabildi.

| Yapılandırma | EPE px (F02 ≤ 1,25) | İleri akış süresi p95 sn (Q01 ≤ 2) |
|---|---|---|
| Farnebäck, ham | 0,90 | 0,04 |
| Farnebäck, tam | 0,56 | 0,07 |
| TV-L1, ham | 2,19 | 4,42 |
| TV-L1, tam | **0,42** | 1,14 (yerel bilgisayarda 1,21) |

- TV-L1 tek başına Farnebäck'ten iyi değil. Üstünlüğü ancak bileşenlerle birlikte ortaya çıkıyor.
- Bileşenler Farnebäck'e de yarıyor (0,90 → 0,56 px).
- Güven haritası: güvenmez işaretlenen noktaların hatası güvenilirlerin 3,5–4 katı. Sürekli güven
  hatalı noktaları daha iyi sıralıyor (AUSE 0,152 → 0,098). Hareket sınırı testi yakalamayı %99'a
  çıkarıyor ama yanlış alarmı ikiye katlıyor; bu yüzden varsayılan değil.
- Sonuçlar bulutta ve yerel bilgisayarda (Windows 11, Intel 13. nesil) aynı çıktı; EPE 3 basamağa kadar aynı.

## 5. Bileşen deneyi (Rapor Bölüm 6.2, Tablo 6.2; Hafta 8)

Her satır M01 → M02 → M03 zincirinin tamamıyla, 48 yapay çiftte ölçüldü (6 senaryo). Ölçüt,
M03'ün verdiği büyüme hızının gerçeğe göre hatası (F03 ≤ %5).

| Deney | Yöntem | Toprak m. | Işık d. | Örtüşme m. | Büyüme hızı hatası % (ort. / ortanca) | F03'ü geçen | Örtüşmede hatalı nokta kullanımı | Süre p95 sn |
|---|---|---|---|---|---|---|---|---|
| EXP-0 | Farnebäck | Kapalı | Kapalı | Kapalı | 29,3 / 29,2 | 0/48 | %100 | 0,02 |
| ABL-1 | TV-L1 | Açık | Kapalı | Kapalı | 107,2 / 20,1 | 1/48 | %100 | 8,35 |
| ABL-2 | TV-L1 | Açık | Açık | Kapalı | 18,7 / 12,5 | 8/48 | %100 | 8,45 |
| ABL-3 (rapordaki tam sistem) | TV-L1 | Açık | Açık | Açık | 16,2 / 9,7 | 8/48 | %11 | 13,27 |
| TAM (ABL-3 + kaba-ince + parlama + toprak takası) | TV-L1 | Açık | Açık | Açık | **11,4 / 5,6** | **22/48** | %18 | **1,42** |

Raporun "ne ölçülecek" sütununa cevaplar:
- **ABL-1, topraktan gelen sahte büyüme:** Toprak maskesi tek başına yetmiyor. Işık dengelemesi
  olmayan TV-L1 ışık değişiminde çöküyor (%617). Ortanca hata ise %29'dan %20'ye iniyor.
- **ABL-2, gölge/ışık değişiminde hata:** En büyük ve anlamlı kazanç bu adımda (p = 0,001).
- **ABL-3, örtüşen yaprak sınırlarında hatalı değerler:** Altta kalan noktaların M03'e girme
  oranı %100'den %11'e iniyor; hata 18,7'den 16,2'ye (p = 0,03).
- **ABL-3, erken tespit:** Yapay kuraklık serisinde (8 set) ışık dengelemeli tüm satırlar, gerçek
  akış kadar erken alarm veriyor ve kuraklığı kaçırmıyor. ABL-1 bir kuraklığı kaçırıyor ve 8 setin
  4'ünde yanlış alarm veriyor. Renk alarmına göre erken tespit süresi ve F1 gerçek veride Sinan'ın
  bölümünde.

Sayılar bulut ölçümü ve PR #11'in M03'üyle. Yerel bilgisayarda main'deki M03 ile yapılan tekrarda
satır sırası aynı, TAM %13,5 / 4,8 (25/48). Yerel süre ölçümü bilgisayar meşgulken yapıldı
(TAM p95 3,43 sn); boş bilgisayarda tekrar ölçülmeli. Ayrıntı: Hafta 8 belgesi Bölüm 8.

Tek bileşen çıkarma (TAM'dan): anlamlı katkılar kaba-ince hizalama (+4,7 puan, p = 0,014), toprak
takası (+1,8, p = 0,006) ve TV-L1'in Farnebäck'e üstünlüğü (+2,0, p = 0,014). Ayrıntı:
`docs/Hafta8_M02_Bilesen_Deneyi_AhmetEren.md`.

## 6. Farklı veri setinde deneme: KOMATSUNA (Hafta 9)

5 komatsuna bitkisi, 295 kare çifti (4 saat arayla, ~10 gün, 190×166 px), her karede elle çizilmiş
yaprak etiketi. Gerçek hareket bilinmediği için ölçütler: akışla taşınan yaprak maskesinin bir
sonraki karenin gerçek etiketiyle örtüşmesi (IoU) ve etiketlerden ölçülen alan büyümesiyle uyum.
Ayarların hiçbiri bu veride yapılmadı.

| Satır | Maske taşıma IoU (sıfır akış 0,840) | Sıfır akıştan kötü çift | Alan büyümesiyle r | Toplam büyüme (gerçek 3,61) | Süre p95 sn |
|---|---|---|---|---|---|
| EXP-0 | 0,924 | 8/295 | 0,76 | 3,59 | 0,03 |
| ABL-3 | 0,898 | 19/295 | 0,47 | 2,09 | 2,25 |
| TAM (TV-L1) | 0,880 | 48/295 | 0,52 | 1,90 | 1,18 |
| TAM (Farnebäck) | **0,923** | **9/295** | **0,85** | **3,33** | 0,25 |

- **Bu veride Farnebäck TV-L1'den iyi** (yapay veri ve Aberystwyth'in tersi). Sıra geliştirme,
  doğrulama ve test bitkilerinin hepsinde aynı (Wilcoxon p < 10⁻⁴³).
- TV-L1 burada büyümeyi yaklaşık yarı yarıya eksik ölçüyor. Olası neden: düşük çözünürlük ve az
  desenli yaprak (ayrıca test edilmedi).
- Sonuç: tek bir "en iyi yöntem" yok. Yüksek çözünürlüklü, desenli yaprakta TV-L1, düşük
  çözünürlüklü düz yaprakta Farnebäck (ikisi de tam bileşenlerle). İkisi de aynı arayüzle
  seçilebiliyor; seçim, veri setinin geliştirme bitkilerinde maske taşıma IoU'suna bakılarak
  yapılmalı.
- M03'ün büyüme hızı alan büyümesinden düşük (yeni yaprak çıkışı akışta görünmez).

Ayrıntı: `docs/Hafta9_M02_Gercek_Veri_ve_Sonuc_Tablolari_AhmetEren.md`.

## 7. Hata analizi (M02 açısından, Bölüm 6.3)

| Hata türü | M02'deki önlem | Ölçülen etki | Kalan sorun |
|---|---|---|---|
| Tip-1 yaprak örtüşmesi | İleri-geri güven haritası | Kapanan noktaların %82–89'u ayıklanıyor | Çevresindeki ~15 px'lik bantta sahte küçülme güven testinden geçiyor. Kaba-ince hizalama, kapanan yaprak yüzünden küçülen maskeyi "küçülme" sanıyor (örtüşmede hata %15 → %23) |
| Tip-3 büyük hareket | Kaba-ince hizalama | Hata %18,5 → %1,8, EPE 5,2 → 0,2 px | — |
| Tip-4 parlama | Parlama giderme | Hafta 3 senaryo deneyinde önerilen yapılandırma parlamada EPE 1,20 px (Farnebäck 1,77) | Bileşen deneyinde büyüme hatasına etkisi yok; yapay lekelerin yumuşak kenarı eşiğin altında kalıyor olabilir |
| Gölge (ışık) | Yerel kontrast normalizasyonu | Genel ışık değişiminde hata %346 → %3,8 | Gölgede hata %23. M01'in toprak nötrlemesi kapatılınca %8'e iniyor: nötrleme gölgeli karede kenarda yapay sınır oluşturuyor olabilir |

Başarısız örnekler gizlenmedi: `outputs/m02/bilesen_deneyi/failures.csv`.

**Beklenmedik girdi (Q02, Hafta 10):** M02 farklı boyutlu kare/maske için `ERR_RESOLUTION_MISMATCH`,
NaN/Inf için `ERR_CORRUPT_INPUT` verir. Siyah ya da düz karede çökmez; güveni 0 yapar ve M03
"düşük güven" uyarısı verir. Boş maskede de çökmez (`tests/test_m02_week10.py`, 11 test).

## 8. M03 doğruluk testleri (rapor 8.1, çapraz test)

`tests/test_m03_accuracy.py`: M03'ün cevabı bilinen durumlarda büyüme hızını ne kadar doğru
bulduğunu ölçen 18 test. Bulduğum iki açık `xfail(strict=True)` ile işaretlendi:
1. **σ = 2 yumuşatmanın kenarda toprağı ortalamaya katması** (hata %3–8). Sinan maskeli
   yumuşatmayla kapattı (PR #11). Bağımsız kontrolümde en kötü hata %0,07'ye indi.
2. **M01 → M02 → M03 zincirinde eksik ölçüm.** Toprak takası (Hafta 7) ve maskeli yumuşatma
   (PR #11) hatayı %6–21'den %1–11'e indirdi. %5 hedefi henüz her bitkide tutmuyor; bu yüzden test
   açık olarak duruyor.

## 9. Sınırlar

- Doğruluk sayıları (EPE, büyüme hatası) yapay veriden; gerçek veride (KOMATSUNA) yalnızca
  maske ve alan üzerinden dolaylı ölçüldü. Aberystwyth bu çalışmada indirilmedi.
- Yapay veride en iyi olan TV-L1, KOMATSUNA'da Farnebäck'in gerisinde kaldı: yöntem seçimi
  veriye bağlı.
- F03 yüzde hata olduğu için yavaş büyüyen bitkide küçük mutlak hatalar büyük yüzdeye dönüşüyor.
- Gölge, parlama ve örtüşmede TAM hâlâ F03'ü geçmiyor (Bölüm 7).
- Akış yeni yaprak çıkışını göremez; büyüme hızı var olan yaprağın genişlemesidir.

## 10. Kod ve komutlar

| Ne | Komut | Çıktı |
|---|---|---|
| Tüm sonuç tabloları | `python scripts/m02_sonuc_tablolari.py` | `outputs/m02/sonuc_tablolari/` |
| Yöntem karşılaştırması | `python scripts/m02_compare_methods.py` | `outputs/m02/karsilastirma/` |
| Bileşen deneyi | `python scripts/m02_bilesen_deneyi.py` | `outputs/m02/bilesen_deneyi/` |
| Gerçek veri | `python scripts/m02_gercek_veri.py` | `outputs/m02/gercek_veri/komatsuna/` |
| Testler | `python -m pytest tests/test_m02_*.py tests/test_m03_accuracy.py` | |
| Final savunma notları | `docs/Hafta10_M02_Final_Savunma_Notlari_AhmetEren.md` | |
