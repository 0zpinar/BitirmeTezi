# Hafta 5 – M02 Ara Savunma Notları (Ahmet Eren Aktaş)

Kapsam: Rapor Bölüm 8.2, 5. hafta kilometre taşı ("her üye kendi modülünü canlı kod üzerinde
açıklayabiliyor mu?"). Ekip MVP'si `scripts/run_week5_mvp.py` (Ahmed) içinde M02 motorları
`SceneFlow4DM02Adapter` üzerinden çalışır; bu not yalnızca M02 kısmını anlatır.

## 1. 5. haftada M02'ye eklenenler

| Ne | Dosya | Neden |
|---|---|---|
| `measure_motion(f1, f2, m1, m2, **RECOMMENDED)` | `src/m02/flow.py` | M02'nin sözleşmesiz tek giriş noktası: akış + güvenilirlik haritası + güvenilir oran + "düşük güven" bayrağı + süre. |
| `select_frame_step(...)` | `src/m02/flow.py` | ADR-02: yapraktaki hareket 1–4 px aralığına düşecek en büyük kare aralığını seçer. |
| `fb_consistency(F, B)` | `src/m02/flow.py` | İleri-geri kontrol iki yerde ayrı ayrı yazılıydı (`flow.py`, `engines.py`); tek fonksiyona toplandı, ikisi de bunu çağırıyor. Sonuç birebir aynı (test: `test_forward_backward_wrapper_matches_core`). |
| `tests/test_m02_week5.py` | `tests/` | 6 test: FB çekirdeği, `measure_motion` hedefleri (F02, Q01), ADR-02 seçimi, **M02 motorlarının MVP köprüsü içinde sözleşmeyi koruması** (şekil, güven ∈ [0,1], toprakta 0 akış, hız = kayma/Δt). |

## 2. Canlı kod sırası (≈ 5 dakika)

1. **Sözleşme** – `src/m02/engines.py`, `TVL1Engine.compute_flow(M01Output) -> M02Output`
   - M01'in float [0,1] RGB karesi → uint8 BGR (`_to_bgr_u8`).
   - İleri akış `F`, geri akış `B` → `fb_consistency` → `confidence_map`.
   - ADR-01: toprak pikselinde `F = 0`, güven = 0. Hız = `F / dt_hours`.
2. **Neden TV-L1 tek başına yetmedi** – `src/m02/flow.py`
   - `preprocess(mode="norm")`: yerel kontrast normalizasyonu, ışık değişiminde TV-L1 hatasını 8,68 → 0,16 px'e indirdi.
   - `remove_glare`: parlak + solgun pikselleri (V ≥ 230, S ≤ 60) çevresinden doldurur (Tip-4).
   - `estimate_affine_from_masks` + `compute_flow_prealigned`: F(x) = A(x + r(x)) − x. Büyük hareketi (Tip-3) afin hizalama yakalar, TV-L1 yalnızca küçük artığı çözer (2,28–3,69 px → 0,27 px).
3. **Güvenilirlik haritası** – `fb_consistency`: x → x+F(x) → geri akışla x'e dönülmeli; hata > 0,5 + 0,05·|akış| ise "güvenilmez". Yaprak örtüşmesi (Tip-1) ve parlama burada elenir. M03, güvenilir oran < %50 ise "düşük güven" uyarısı verir.
4. **Kanıt** – terminalde:
   ```powershell
   .\.venv\Scripts\pytest.exe tests/test_m02_synth.py tests/test_m02_flow.py tests/test_m02_week3.py tests/test_m02_week5.py
   .\.venv\Scripts\python.exe scripts/m02_run_scenarios.py --n-plants 5
   ```

## 3. Gösterilecek sayılar (yapay veri, gerçek akış biliniyor)

| Ölçüt | Hedef | Sonuç |
|---|---|---|
| Kayma hatası (EPE), 8 zor senaryonun en kötüsü (önerilen yapılandırma) | ≤ 1,25 px (F02) | 1,20 px (parlama), 8/8 senaryo geçti |
| Gerçek Aberystwyth yapraklarında `TVL1Engine` (Ahmed'in T-VER-01 koşusu) | EPE ≤ 0,20 px, diverjans MAE ≤ %5 | 0,16 px, %0,81 |
| Süre, 1024×1024 HD, uçtan uca (Ahmed, i7-13700HX, `max_flow_dim=384`) | p95 ≤ 1,8 sn (Q01) | TV-L1 1,49 sn, Farnebäck 1,00 sn |

Not: Aberystwyth ve HD süre sayıları Ahmed'in bilgisayarında ölçüldü (`docs/Hafta5_Uctan_Uca_MVP_ve_Ara_Savunma_Raporu.md`).

## 4. Olası jüri soruları ve kısa cevaplar

- **"Neden Farnebäck değil TV-L1?"** Farnebäck yerel pencereyle çalışır; desensiz (düz) yaprakta pencere içinde bilgi yok (aperture problemi). TV-L1 tüm alanı birlikte çözer ve kenarları korur. Gerçek yaprakta Farnebäck diverjans hatası %24, TV-L1 %0,8.
- **"Güvenilirlik eşiği neden 0,5 + 0,05·|akış|?"** Sabit 0,5 px, interpolasyon ve gürültüden gelen küçük tutarsızlıkları kabul eder; %5'lik kısım büyük harekette doğal olarak büyüyen hatayı tolere eder. 6. haftada bu eşiğin ne kadar doğru "kötü noktaları" yakaladığı ölçülecek.
- **"Gerçek veride doğruluğu nasıl biliyorsunuz?"** Gerçek fotoğrafta her pikselin gerçek hareketi bilinmez. Bu yüzden (1) gerçek yaprak dokusunu bilinen oranda büyüten yapay çiftler (`synth.py`) ve (2) Green teoremi tutarlılığı (Sinan/Ahmed) kullanılıyor.
- **"Kare aralığı neden önemli?"** Hareket < 1 px ise büyüme gürültüde kaybolur, > 4 px ise akış bozulur. `select_frame_step` bu aralığı veri üzerinden seçer (ADR-02).

## 5. Haftalık 4 soru (Bölüm 8.3)

1. **Çözülen problem:** M02'nin ekip hattına (M01 → M02 → M03) tek bir giriş noktası ve sözleşme ile bağlanması; ileri-geri kontrolün tek yerde toplanması.
2. **Tasarım kararı:** Güvenilirlik testi motorların içinde kopyalanmak yerine `fb_consistency` fonksiyonunda tutuldu; böylece 6. haftada eşiği değiştirmek tek satır olacak.
3. **Kanıt:** `tests/test_m02_week5.py` (6 test) + tüm ekip testleri birlikte geçiyor (88/88, 8 Aralık `main` ile).
4. **Gelecek haftanın riski:** Güvenilirlik haritasının yaprak örtüşmesini gerçekten yakalayıp yakalamadığı henüz ölçülmedi. B-planı: ikili harita yetmezse sürekli güven (0–1) ve hareket sınırı kontrolü eklenecek; adil karşılaştırma için tüm yöntemler aynı veri, aynı bilgisayar ve aynı süre ölçüm koduyla koşturulacak.
