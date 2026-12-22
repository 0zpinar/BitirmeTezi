# Hafta 9 – Farklı Veri Setinde Deneme (KOMATSUNA) ve Tek Komutla Sonuç Tabloları (Ahmet Eren Aktaş)

Rapor 8.1'deki ikinci görevimin kalan iki parçası: "farklı veri setlerinde deneme" ve "sonuç
tabloları". 8–9. hafta kilometre taşı: "Sonuçlar ... tek komutla tekrar üretilebiliyor mu?
Başarısız örnekler açıkça raporlandı mı?"

## 1. Tek komutla sonuç tabloları

```
python scripts/m02_sonuc_tablolari.py            # eksik deneyleri koşturur, var olanları kullanır
python scripts/m02_sonuc_tablolari.py --yeniden  # hepsini baştan koşturur
python scripts/m02_sonuc_tablolari.py --hizli    # hızlı deneme
```

Bu komut M02'nin üç deneyini toplar:
- Hafta 6 yöntem karşılaştırması,
- Hafta 8 bileşen deneyi (Tablo 6.2),
- Hafta 9 KOMATSUNA.

Çıktısı `outputs/m02/sonuc_tablolari/M02_Sonuc_Tablolari.md` ve `ozet.csv`. Dosyanın başında git
commit numarası, tarih ve rapor hedeflerine göre bir özet tablo var (F02, F03, Q01). Gerçek veri
indirilmemişse o deney atlanır ve bu durum tabloya açıkça yazılır.

## 2. KOMATSUNA'da deneme

**Veri:** 5 komatsuna bitkisi, her biri 60 kare, 4 saat arayla (yaklaşık 10 gün), 190×166 px.
Her karenin elle çizilmiş yaprak etiketi var. Toplam 295 kare çifti. Veri, Ahmed'in
`prepare_datasets.py` betiğiyle indirildi ve standart şemaya çevrildi.

**Ölçütler.** Gerçek veride her pikselin gerçek hareketi bilinmediği için EPE ölçülemez. Bunun
yerine:
1. **Maske taşıma IoU:** kare1'in yaprak etiketi akışla kare2'ye taşınır ve kare2'nin gerçek
   etiketiyle örtüşmesi ölçülür. Hiç hareket olmadığını varsayan sıfır akışla karşılaştırılır.
2. **Görüntü uyum hatası:** kare1 noktası ile kare2'de akışın gösterdiği noktanın parlaklık farkı.
3. **Alan büyümesi uyumu:** etiketlerden ölçülen alan büyümesi ln(A2/A1)/Δt ile akışın öngördüğü
   alan büyümesi karşılaştırılır. Akışın öngördüğü değer, kare1 maskesi akışla taşınınca oluşan
   alandan hesaplanır.

Maske olarak M01 yerine veri setinin kendi etiketi kullanıldı. Böylece fark yalnızca M02'den
geliyor. Ayarların hiçbiri bu veride yapılmadı.

Kod: `src/m02/realdata.py`, komut: `python scripts/m02_gercek_veri.py`, testler:
`tests/test_m02_week9.py`.

### Sonuçlar (Ahmet Eren'in bilgisayarı: Windows 11, Intel 13. nesil, 1 iş parçacığı)

Sıfır akışla maske IoU 0,840.

| Satır | Maske taşıma IoU | IoU kazancı | Sıfır akıştan kötü çift | Alan büyümesiyle r | Toplam büyüme (gerçek 3,61) | Süre p95 sn |
|---|---|---|---|---|---|---|
| EXP-0 (Farnebäck, hepsi kapalı) | 0,924 | +0,083 | 8/295 | 0,76 | 3,59 | 0,03 |
| ABL-1 | 0,899 | +0,059 | 20/295 | 0,38 | 2,46 | 1,22 |
| ABL-2 | 0,898 | +0,058 | 19/295 | 0,47 | 2,09 | 1,16 |
| ABL-3 | 0,898 | +0,058 | 19/295 | 0,47 | 2,09 | 2,25 |
| TAM (TV-L1) | 0,880 | +0,039 | 48/295 | 0,52 | 1,90 | 1,18 |
| **TAM (Farnebäck)** | **0,923** | **+0,083** | **9/295** | **0,85** | **3,33** | **0,25** |

Toplam büyüme: tüm dizi boyunca Σ g·Δt, bitkiler ortalaması (log alan oranı biriminde; 3,61 ≈ alanın
37 katına çıkması).

**Bölmelere göre aynı sonuç** (`data/splits/komatsuna_5plants_split.json`):

| Bölme (bitki) | TAM (TV-L1) IoU kazancı | TAM (Farnebäck) IoU kazancı | r: TV-L1 / Farnebäck |
|---|---|---|---|
| dev (p03, p04, p05) | +0,043 | +0,093 | 0,55 / 0,88 |
| val (p02) | +0,035 | +0,080 | 0,70 / 0,88 |
| test (p01) | +0,032 | +0,057 | 0,28 / 0,77 |

## 3. Yorum

1. **Bu veri setinde Farnebäck, TV-L1'den iyi.** Bu, yapay veriden ve Ahmed'in Aberystwyth
   koşusundan farklı bir sonuç; sırayı geliştirme, doğrulama ve test bitkilerinin üçü de
   gösteriyor. TAM yapılandırmada Farnebäck'in maske IoU'su ortalama 0,044 daha yüksek
   (295 çift, Wilcoxon p < 10⁻⁴³). Küçük, orta ve büyük bitki dönemlerinin üçünde de Farnebäck önde.
2. **TV-L1 bu veride büyümeyi eksik ölçüyor.** Akışın öngördüğü toplam büyüme gerçeğin yarısı
   kadar (1,90 / 3,61); Farnebäck'te 3,33 / 3,61. Olası neden: görüntüler düşük çözünürlüklü
   (190×166) ve yapraklar az desenli; TV-L1'in düzenlileştirmesi küçük yaprak hareketini
   bastırıyor. Bu neden ayrıca test edilmedi.
3. **Bileşenler bu veride katkı vermiyor.** Beyaz, düz arka planda toprak maskesi ve toprak takası
   gereksiz. Işık da kontrollü olduğu için ışık dengelemenin etkisi küçük.
4. **M03'ün büyüme hızı alan büyümesinden düşük** (toplam 1,5–2,3 / 3,61). Bu beklenen bir
   durum: M03 var olan yaprağın genişlemesini ölçer, yeni yaprak çıkışını göremez. Sinan da aynı
   veride bunu bulmuştu (`docs/Hafta2-8_M03_...` Bölüm 3.4).
5. **Süre:** tüm satırlar Q01 (≤ 2 sn) içinde. Tek istisna ABL-3 (p95 2,25 sn): kaba-ince hizalama
   olmadan ileri ve geri akış birlikte hedefi aşıyor.

**Sonuç ve öneri:** M02 için tek bir "en iyi yöntem" yok.
- Yüksek çözünürlüklü, desenli yaprakta (yapay veri, Aberystwyth) TV-L1 tam yapılandırma daha iyi.
- Düşük çözünürlüklü, düz yaprakta (KOMATSUNA) Farnebäck tam yapılandırma daha iyi.

Her iki yapılandırma da aynı arayüzle seçilebiliyor:
- `TVL1Engine(bg_swap=True)`
- `FarnebackEngine(prep="norm", deglare=True, prealign=True, bg_swap=True)`

Seçim, ileride veri setinin geliştirme bitkilerinde maske taşıma IoU'suna bakılarak yapılmalı.
Bu, bu deneyde yapılanla aynı yöntem.

## 4. Başarısız örnekler (gizlenmeden)

TAM (TV-L1) 48 çiftte sıfır akıştan kötü; TAM (Farnebäck) 9 çiftte. En kötüleri p04'ün son
günleri: alan 9 000–14 000 px'e ulaşınca yapraklar üst üste biniyor (IoU 0,85 → 0,74). Tam liste:
`outputs/m02/gercek_veri/komatsuna/per_pair.csv` (`iou_flow < iou_zero`).

## 5. Yapılmayanlar

- Aberystwyth (3,6 GB) indirilmedi. Bu veride gerçek yaprak sonuçları Ahmed'in koşularında var:
  TV-L1 diverjans hatası %2,0, Farnebäck %21,6 (`docs/Hafta6_Alternatif_Akis_R03_ve_Kuraklik_Stres_Hatti.md`).
  `m02_gercek_veri.py --dataset aberystwyth --period 0.25` aynı ölçümü yapar, ancak etiketli kare
  gerektirir.
- Bu sonuçlara göre yöntem seçimini otomatikleştiren bir kural yazılmadı.

## 6. Haftalık 4 soru (Bölüm 8.4) – Hafta 9

1. **Çözülen problem:** Gerçek hareketin bilinmediği gerçek veride M02'yi ölçmek ve tüm M02
   deneylerini tek komutla üretmek.
2. **Karar:** EPE yerine veri setinin kendi yaprak etiketleri kullanıldı: maske taşıma IoU ve
   alan büyümesi uyumu. Yalnızca görüntü uyum hatası tek başına yetmez, çünkü akış yanlış yere
   giderek de parlaklığı eşleyebilir. Yöntem seçimi tek bir "en iyi"ye bağlanmadı, çünkü sonuç
   veriye göre değişti.
3. **Kanıt:** `tests/test_m02_week9.py` (4 test). KOMATSUNA'da 295 çift; sıra dev, val ve test
   bitkilerinde aynı. `m02_sonuc_tablolari.py` bulutta ve yerel bilgisayarda çalıştı.
4. **Risk:** Final savunmada beklenmedik girdi. B-planı: M02 girdi denetimi ve dokusuz kare
   kontrolü (Hafta 10).
