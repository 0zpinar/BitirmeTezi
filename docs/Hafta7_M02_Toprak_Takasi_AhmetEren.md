# Hafta 7 – M02 Toprak Takası: Yaprak Kenarında Eksik Ölçülen Büyümenin Giderilmesi (Ahmet Eren Aktaş)

## Sorun

M03 doğruluk testleri (`docs/Hafta7_M03_Dogruluk_Testleri_AhmetEren.md`) M01 → M02 → M03
zincirinde büyüme hızının %6–21 **eksik** ölçüldüğünü gösterdi. Kayma hatası (EPE) küçük
(~0,15 px) olduğu hâlde büyüme (diverjans, yani kaymanın türevi) yanlı çıkıyordu.

Tanı (kenardan uzaklığa göre bant bant ölçüldü):
- Yalnızca maske tabanlı afin hizalama düzgün büyümeyi %1 içinde buluyor.
- Bozulma artık TV-L1 akışında: kare2 afinle çekilince **durağan toprak da çekiliyor** ve artık
  akışta ters yönde "büzülüyormuş" gibi görünüyor. Düzenlileştirme bu sahte hareketi yaprak
  kenarına taşıyor.
- TV-L1 parametreleri (katman, iterasyon, λ, medyan filtre) yanlılığı değiştirmiyor; sorun
  hesap ayarı değil, girdi.

## Çözüm: `compute_flow_prealigned(..., bg_swap=True)`

Çekilmiş kare2'de, iki karede de bitki olmayan yere (2 px güvenlik payı, 3 px yumuşak geçiş)
kare1'in kendi toprağı konur. Toprak gerçekte durağan olduğu için artık hareketi 0 olur.

İlk denemede ham kare1 toprağı ışık değişiminde yaprak kenarında dikiş bıraktı (EPE 0,14 → 0,90 px).
Bu yüzden kare1'in toprağı önce kare2'nin ışığına uyduruluyor (`_match_lighting`): toprakta
maskeli Gauss ortalamasıyla yerel parlaklık oranı.

## Sonuçlar (TV-L1, norm + parlama giderme + kaba hizalama; ayarda kullanılmamış tohumlar)

| Durum | Çift | EPE px önce → sonra | Ort. büyüme hızı hatası % önce → sonra |
|---|---|---|---|
| Temel | 16 | 0,138 → 0,114 | 11,5 → 6,7 |
| Genel ışık değişimi | 8 | 0,141 → 0,115 | 10,0 → 5,2 |
| Gölge | 8 | 0,288 → 0,274 | 24,2 → 18,9 |
| Kusurlu maske (IoU ≈ 0,90) | 16 | 0,189 → 0,181 | 15,9 → 12,1 |
| Çok kusurlu maske (IoU ≈ 0,80) | 16 | 0,611 → 0,716 | 50,2 → 56,8 |

- M01'in hedef maske kalitesinde (IoU ≥ 0,90) hem kayma hem büyüme hatası iyileşiyor.
- **Sınır:** Çok kusurlu maskede (IoU ≈ 0,80, M01 hedefi 0,92'nin çok altı) kötüleşiyor, çünkü
  yanlış "toprak" denen yaprak parçaları takas ediliyor. Güvenlik payı 0 → 2 px bunu kısmen
  azalttı (EPE 0,774 → 0,716).
- Süre kısaldı: 320×320 çiftte ileri akış 0,50 → 0,28 sn (3 çift ortalaması). Toprak durağan kaldığı
  için artık akış daha çabuk yakınsıyor.

## Ekip hattına etkisi

- `RECOMMENDED` ve `measure_motion` (M02'nin kendi giriş noktası) artık `bg_swap=True` kullanıyor.
- Ekip sözleşmesinde seçenek: `TVL1Engine(bg_swap=True)`. **Varsayılan değişmedi**, çünkü
  Ahmed'in MVP ve T-VER-01 sayıları değişir; açılması ekip kararı.
- `tests/test_m03_accuracy.py` zincir testi artık `bg_swap=True` ile koşuyor: 4 bitkide zincir hatası
  %6–21'den %1–16'ya indi. %5 hedefi henüz tutmadığı için test hâlâ "bilinen açık".

## Kalan açık

Düzgün olmayan büyümede akış, yerel büyüme farklarını yumuşatıp hâlâ ~%10 eksik ölçüyor (en kötü
bitkide ~%20). Bu, akışın kendisinden geliyor; TV-L1 ayarlarıyla değişmedi. 8. haftadaki bileşen
deneyinde (ABL) ele alınacak. M03'ün kenar yumuşatma açığı (Sinan) ayrıca düzeltilince zincir
hatası biraz daha azalacak.

Testler: `tests/test_m02_week7.py` (6 test).

## Haftalık 4 soru (Bölüm 8.4) – Hafta 7

1. **Çözülen problem:** M03 doğruluk testlerinin gösterdiği zincir hatası: M01 → M02 → M03'te
   büyüme %6–21 eksik ölçülüyordu.
2. **Karar:** Sorun M02'nin girdisinde bulundu: hizalama durağan toprağı da çekiyordu. Bu yüzden
   TV-L1 ayarları değiştirilmedi; ayarlar yanlılığı değiştirmiyordu. Onun yerine toprak takası
   eklendi. Ham kare1 toprağı ışık değişiminde dikiş bıraktığı için elendi; ışığı uydurulmuş
   toprak seçildi.
3. **Kanıt:** Temel senaryoda büyüme hatası %11,5'ten %6,7'ye, ışık değişiminde %10'dan %5,2'ye
   indi. Kötüleştiği durum (IoU ≈ 0,80 maske) gizlenmedi. Kanıtlar `tests/test_m02_week7.py` ve
   `tests/test_m03_accuracy.py` içinde.
4. **Risk:** %5 hedefi zincirde henüz tutmuyor. B-planı: bileşen deneyinde (Hafta 8) hangi
   bileşenin ne kadar katkı verdiği ölçülecek; M03 tarafındaki kenar yanlılığı test dosyasında açık olarak
   işaretlendi; Sinan sonra PR #11 ile kapattı.
