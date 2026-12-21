# Hafta 10 – M02 Final Savunma Notları (Ahmet Eren Aktaş)

Rapor 8.3, 10. hafta: "Final raporu ve canlı uygulama savunması. Danışman: beklenmedik girdide
sistemin davranışını açıklama ve canlı kod değişikliği yapabilme." Bu not M02 ve deneyler kısmım
için.

## 1. Canlı gösterim sırası (≈ 5–7 dakika)

1. **Sözleşme.** `src/m02/engines.py`, `TVL1Engine.compute_flow(M01Output) -> M02Output`.
   Sırasıyla:
   - girdi denetimi (`check_inputs`),
   - ileri akış `F` ve geri akış `B`,
   - `reliability_map` ile güven haritası,
   - dokusuz kare kontrolü,
   - ADR-01: toprakta akış 0.
2. **Yöntem.** `src/m02/flow.py`:
   - `preprocess("norm")`: ışık dengeleme,
   - `remove_glare`: parlama giderme,
   - `compute_flow_prealigned`: kaba-ince hizalama, içinde toprak takası (`bg_swap`).
3. **Testler.** `python -m pytest tests/test_m02_*.py tests/test_m03_accuracy.py`
4. **Tüm sonuçlar tek komutla.** `python scripts/m02_sonuc_tablolari.py` ile
   `outputs/m02/sonuc_tablolari/M02_Sonuc_Tablolari.md` açılır. Sonuçlar hazırsa saniyeler sürer.

## 2. Gösterilecek sayılar

| Ölçüt | Hedef | Sonuç | Kaynak |
|---|---|---|---|
| Kayma hatası (EPE), yapay test, TV-L1 tam | ≤ 1,25 px (F02) | 0,42 px (Farnebäck tam 0,56) | Hafta 6 |
| Büyüme hızı hatası, zincir, TAM | ≤ %5 (F03) | ortanca %5,6; 48 çiftin 22'si geçiyor; temel, ışık ve büyük harekette %1,8–3,9 | Hafta 8 |
| Süre, TAM, 320×320 | ≤ 2 sn (Q01) | p95 1,42 sn (bulut), TV-L1 tam ileri akış p95 1,21 sn (boş yerel bilgisayar) | Hafta 6, 8 |
| Gerçek veri, KOMATSUNA, maske taşıma IoU | — | sıfır akış 0,840 → Farnebäck tam 0,923, TV-L1 tam 0,880 | Hafta 9 |
| Deneylerin tek komutla tekrarı | kişisel ölçüt | `m02_sonuc_tablolari.py`, bulutta ve yerel bilgisayarda | Hafta 9 |

## 3. Beklenmedik girdide M02 ne yapar? (`tests/test_m02_week10.py`)

| Girdi | Davranış |
|---|---|
| Kareler veya maskeler farklı boyutta | `PlantKinematicsError [ERR_RESOLUTION_MISMATCH]`, mesajda boyutlar yazar |
| Görüntüde NaN / Inf | `CorruptInputError [ERR_CORRUPT_INPUT]` |
| Siyah ya da tamamen düz kare (yaprakta parlaklık değişimi < 2/255) | Çökmez; güven haritası 0 olur, M03 `WARN_LOW_CONFIDENCE` verir |
| Boş maske / tek piksellik maske | Çökmez; güven 0, M03 "güvenilir piksel yok" uyarısı verir |
| Gri (tek kanallı) görüntü | Çalışır |
| Çok büyük hareket | Kaba-ince hizalama karşılıyor; dizide `select_frame_step` hareketi 1–4 px yapan kare aralığını seçer (ADR-02) |
| Yaprak örtüşmesi | Kapanan noktaların %82–89'u güvenilmez işaretlenir; çevresindeki sahte küçülme bandı bilinen açık |

Karanlık ya da bozuk kareyi baştan reddetmek M01'in işi (Q02, `is_valid`). M02 ise kendisine
anlamsız bir kare gelirse bunu sessizce "hareket yok" diye geçirmez.

## 4. Canlı kod değişikliği için hazır örnekler

| İstek | Nerede | Ne değişir |
|---|---|---|
| "Farnebäck ile çalıştır" | `FarnebackEngine(prep="norm", deglare=True, prealign=True, bg_swap=True)` | KOMATSUNA'da daha iyi olan yapılandırma |
| "Güven eşiğini gevşet/sıkılaştır" | `TVL1Engine(tol_abs=..., tol_rel=...)` (varsayılan 0,5 ve 0,05) | Güvenilir nokta oranı; M03'ün düşük güven uyarısı |
| "Sürekli güven kullan" | `TVL1Engine(confidence_mode="soft")` | Güven 0–1; M03 0,5 eşiğiyle aynı kümeyi kullanır |
| "Hareket sınırı testini aç" | `TVL1Engine(boundary_check=True)` | Örtüşme yakalama %99, ama yanlış alarm iki kat |
| "Toprak takasını kapat" | `TVL1Engine(bg_swap=False)` | Zincir hatası artar (Hafta 8: +1,8 puan) |
| "TV-L1 düzgünlüğü" | `flow.py`, `TVL1_DEFAULTS["lambda_"]` (0,5) | Büyük λ: daha az yumuşatma, daha gürültülü |
| "Bir bileşeni deneyde kapat" | `src/m02/ablation.py`, `FULL` sözlüğü | `m02_bilesen_deneyi.py --quick` ile birkaç dakikada sonuç |

## 5. Olası sorular ve kısa cevaplar

- **"TV-L1 mi Farnebäck mi?"** Veriye bağlı.
  - Yüksek çözünürlüklü, desenli yaprakta TV-L1 daha iyi: yapay veride EPE 0,42 / 0,56 px;
    Aberystwyth'te (Ahmed) diverjans hatası %2,0 / %21,6.
  - KOMATSUNA'da (190×166 px, düz yaprak) Farnebäck daha iyi: maske IoU 0,923 / 0,880.
  - Seçimi veri setinin geliştirme bitkilerinde yaparız; ikisi de aynı arayüzde.
- **"F03 tutuyor mu?"**
  - M03 tek başına, gerçek akışla tutuyor: en kötü %0,07 (PR #11 sonrası).
  - Zincirde temel, ışık ve büyük hareket senaryolarında tutuyor.
  - Gölge, parlama ve örtüşmede tutmuyor. Nedenleri ölçülüp yazıldı, başarısız örnekler gizlenmedi.
- **"Ahmed'in ablasyon tablosuyla farkı?"** Onunki gerçek yaprak dokusuyla. Benimki zincirin
  tamamını, M02'nin gerçek koduyla ve bilinen cevapla ölçüyor; ikisi birbirini tamamlıyor.
- **"Neden bazı bileşenler bazen zarar veriyor?"**
  - Işık dengeleme parlamada zarar veriyor: olası neden, lekelerin kenarlarını büyütmesi.
  - Toprak nötrleme gölgede zarar veriyor.
  - Kaba-ince hizalama örtüşmede zarar veriyor: kapanan yaprak maskeyi küçültüyor, hizalama
    bunu "küçülme" sanıyor.
  - Bunları ortalamada saklamadık; senaryo bazında raporladık.
- **"Gerçek veride doğruluğu nasıl biliyorsunuz?"** EPE bilinmiyor. Bunun yerine veri setinin
  yaprak etiketlerini akışla taşıyıp bir sonraki etiketle örtüşmesine ve alan büyümesiyle
  uyumuna bakıyoruz (KOMATSUNA).
- **"Adil mi?"** Aynı çiftler, ayarda kullanılmamış tohumlar, aynı bilgisayar ve iş parçacığı,
  ısınma, karışık sıra, eşleştirilmiş Wilcoxon + Holm. Her bileşen iki yönteme de verildi.

## 6. Haftalık 4 soru (Bölüm 8.4) – Hafta 10

1. **Çözülen problem:** Final rapor bölümünün yazılması ve M02'nin beklenmedik girdide
   anlaşılır davranması (boyut farkı, NaN, dokusuz kare).
2. **Karar:** Boyut farkı ve NaN'de kodlu hata fırlatılıyor; M03'ün yaklaşımıyla aynı. Dokusuz
   karede hata yerine güven 0 veriliyor, çünkü tek kötü kare tüm dizinin çalışmasını
   durdurmamalı; M03 bu durumda zaten uyarı veriyor.
3. **Kanıt:** `tests/test_m02_week10.py` (11 test); tüm proje testleri geçiyor. Bulut
   ortamındaki tek istisna Ahmed'in R06 testi; o test main'de de aynı şekilde kırmızı.
4. **Risk:** Savunmada beklenmedik veri seti. B-planı: `m02_gercek_veri.py` herhangi bir
   standart şemalı klasörde çalışıyor; yöntem seçimi tek satır.
