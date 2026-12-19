# M03 Büyüme Hesabı Doğruluk Testleri (Ahmet Eren Aktaş)

Kapsam: Rapor 8.1 ("her üye başka bir üyenin modülüne test yazar"): Ahmet Eren, Sinan'ın M03
modülü için büyüme hesabı doğruluk testlerini yazar. Hedef F03: büyüme hızı hatası ≤ %5.

Dosya: `tests/test_m03_accuracy.py` (18 test; 16 geçiyor, 2 bilinen açık `xfail`).
Veri: M02'nin yapay büyüme üreteci; her pikselin gerçek kayması ve diverjansı biliniyor.
Sabit tohumlu, internet ve veri seti gerektirmiyor, ~4 saniyede çalışıyor.

## Geçen testler: M03 cevabı bilinen durumlarda doğru

| Test | Ne kontrol ediliyor | Sonuç |
|---|---|---|
| Düzgün büyüme (s = 1,01 / 1,02 / 1,05; Δt = 0,25 / 1 / 4 sa) | div = 2(s−1)/Δt | 9 durumda da hata < %1 |
| Δt ölçeklemesi | Δt iki katına çıkınca hız yarıya iner | birebir |
| Öteleme | kayan ama büyümeyen bitki | büyüme ve dönme 0 |
| Dönme (2°) | div = 2(cos θ − 1), \|curl\| = 2 sin θ | ikisi de tam |
| Gürültü | büyümesiz harekete 0,2 px gürültü | sahte büyüme < gerçek büyümenin 1/20'si |
| Green tutarlılığı | alan integrali = sınır akışı | uyum ≥ 0,95 (düzgün ve düzgün olmayan) |
| Düşük güven | M02 yaprağın %60'ına güvenmiyor, orada çöp akış | uyarı veriliyor, büyüme hızı yine %2 içinde |

## Bilinen açıklar (xfail, strict)

`strict=True` olduğu için açık kapatılınca test "XPASS" olup kırmızıya döner; o zaman işaret kaldırılır.

1. **M03 kenar yanlılığı (Sinan):** `sigma=2` Gauss yumuşatma, yaprak kenarında topraktaki sıfır
   akışı da ortalamaya katıyor. Gerçek akış verildiğinde bile kenardan 2–5 px'lik bantta büyüme
   ~%37 düşük çıkıyor. Düzgün büyümede ortanca bundan etkilenmiyor (< %1), ama düzgün olmayan
   büyümede 6 bitkide hata %3–8 (en kötü %7,9, hep eksik yönde).
   **Öneri:** maskeli (normalize) yumuşatma: `G*(u·m) / G*(m)`. Prototipte ortalama hata %5,4'ten %2,2'ye indi.

2. **M02 → M03 zinciri (Ahmet Eren):** M01'in arka plan nötrlemesi + `TVL1Engine` + M03 zincirinde
   4 bitkide büyüme hızı %6–21 eksik ölçülüyordu. Nedeni kaba hizalamada toprağın da çekilip artık
   akışa sızmasıydı. 7. haftada toprak takası eklendi (`docs/Hafta7_M02_Toprak_Takasi_AhmetEren.md`):
   zincir hatası `TVL1Engine(bg_swap=True)` ile %1–16'ya indi. %5 henüz tutmadığı için test açık kalıyor.

Not: Ahmed'in gerçek Aberystwyth verisindeki T-VER-01 sonuçları (TV-L1 diverjans hatası %2,02)
farklı bir ölçüt ve daha geniş yapraklar üzerinde; bu testlerdeki rozetler kasıtlı olarak ince ve zor.
