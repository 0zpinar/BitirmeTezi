# Zaman-Atlamalı (Time-Lapse) Görüntü Dizilerinde Elastik Optik Akış ve Kinematik Alan Analizi ile 4B Bitki Büyüme Dinamiği ve Erken Stres Tespiti

**Bilgisayar Mühendisliği Bitirme Projesi (10 Haftalık Geliştirme Deposu)**

## Ekip ve Modüler Sorumluluk Dağılımı

| Ekip Üyesi | Birincil Modül Sorumluluğu | Çapraz Test / Doğrulama Görevi |
|---|---|---|
| **Ahmed Taha Özpınar** | **M01**: Veri Hattı, Kolorimetrik/Retinex Aydınlatma Normalizasyonu, Bitki ROI Segmentasyonu ve ECC/ORB Homografi Hizalama (`src/m01/`) | Ahmet Eren Aktaş'ın M02 Optik Akış modülü için merkez-odaklı Sentetik Bükülme (`T-VER-01`) testleri (`src/verification/`) |
| **Ahmet Eren Aktaş** | **M02**: Elastik Optik Akış Motorları (Farnebäck, TV-L1, RAFT), İleri-Geri Örtüşme Tespiti ve TPS/Faz Korelasyonu (`src/m02/`) | Sinan Kabak'ın M03 modülü için sayısal kararlılık ve Poligonal Green Teoremi (`T-VER-02`) testleri |
| **Sinan Kabak** | **M03 & M04**: Kinematik Diferansiyel Operatörler (Diverjans, Curl, WLS Afin Gradyan), Sirkadiyen Stres İndeksi ve Masaüstü Analiz Arayüzü (`src/m03/`, `src/m04/`) | Ahmed Taha Özpınar'ın M01 modülü için negatif/sınır durum (`T-ROB-01`) testleri |

---

## Dizin Yapısı

```text
Geliştirme/
├── pyproject.toml                  # Paket tanımı ve pytest ayarları
├── requirements.txt                # Sabitlenmiş sanal ortam bağımlılıkları
├── Birlestirilmis_Final_Teknik_Raporu.pdf  # 10. Hafta Birleştirilmiş Final Teknik Raporu (12–18 sf)
├── src/
│   ├── common/                     # M01–M04 resmi veri sözleşmeleri ve hata kodları (ERR_INVALID_FRAME vb.)
│   │   ├── contracts.py
│   │   └── errors.py
│   ├── m01/                        # [Ahmed Taha Özpınar] Veri Hattı, ROI, Retinex/CLAHE ve ECC Hizalama
│   │   ├── splitter.py             # %60/%20/%20 Plant-ID Disjoint Split (Veri sızıntısı önleyici)
│   │   ├── schema.py               # Standart şema okuyucu/yazıcı + 24sa eş-faz & çok-adımlı pencere
│   │   ├── tray_cropper.py         # Aberystwyth 20-saksı kırpma + R05 ECC/ORB mikro-titreme telafisi
│   │   ├── preprocessing.py        # ExG/LAB ROI, Tip-2 yosun eleme, ADR-01 erozyon, ışık normalizasyonu
│   │   ├── diagnostics.py          # Hafta 3: ADR-01 sınır ablasyonu, ADR-02 adaptif adım k ve R02 SNR
│   │   ├── depth_anchoring.py      # Hafta 4: ADR-03 arka plan derinlik çıpalama, z0 ve 10-günlük seri koşucusu
│   │   └── drought_pipeline.py     # Hafta 6–7: ExG/LAB kloroz, OPPD 1:1 tuval, NGB mısır ROI, R05 raf hizalama & yan sarkma
│   ├── m02/                        # [Ahmet Eren Aktaş] Farnebäck & TV-L1 akış motorları (engines.py, flow.py)
│   ├── m03/                        # [Sinan Kabak] Kinematik Türev & Stres Analizörü (kinematics.py, stres.py)
│   ├── m04/                        # [Sinan Kabak] Deney Raporlama & PC GUI arayüzü (ExperimentReporterBase)
│   └── verification/               # [Ahmed Taha Özpınar] T-VER-01, R01, 4B, MVP, R03/F04, R06, Ablasyon & F05 PC GUI
│       ├── synthetic_simulator.py
│       ├── m02_harness.py
│       ├── scene_flow_4d.py
│       ├── mvp_pipeline.py
│       ├── week6_method_b_r03.py
│       ├── week7_r06_and_maize_validation.py
│       ├── week8_ablation_and_error_analysis.py
│       ├── week8_pc_gui_session.py
│       ├── week9_pc_gui_and_acceptance.py
│       └── external_validation.py
├── scripts/
│   ├── prepare_datasets.py         # 4 benchmark grubu + Zenodo 10991581 mısır indirme, şema dönüştürme ve doğrulama
│   ├── generate_synthetic_benchmark.py      # T-VER-01 sentetik test çifti üreteci (--real-dir ve 500 çift destekli)
│   ├── evaluate_m01_real_benchmark.py       # Hafta 2: Gerçek GT maskelerde F01 (mIoU & gama sapması) doğrulayıcı
│   ├── evaluate_m02_verification.py         # Hafta 2–5: M02 motorları için T-VER-01, R01, TPS ve PR #2 koşucusu
│   ├── evaluate_m01_week3_adr_proofs.py     # Hafta 3: ADR-01 (>= %40), R05 ECC ve R02 SNR kanıt deneyleri
│   ├── evaluate_week4_4d_komatsuna.py       # Hafta 4: 4B Lagrangian dz + RANSAC düzlem ve 10-günlük sirkadiyen seri
│   ├── run_week5_mvp.py                     # Hafta 5: Tek komutlu M01->M02->M03->M04 Ara Savunma MVP boru hattı
│   ├── evaluate_week6_raft_r03_and_drought.py # Hafta 6: Yöntem A vs B/R03 adil karşılaştırma ve F04 erken stres doğrulaması
│   ├── evaluate_week7_r06_and_real_maize.py   # Hafta 7: R06 yoğun örtüşme/doygunluk, gerçek bileşen merdiveni ve gerçek mısır
│   ├── evaluate_week8_ablation_and_errors.py  # Hafta 8: Tablo 6.2 EXP-0/ABL-1..4, 4-grup çapraz genelleme ve Tip-1..4 hata analizi
│   ├── launch_week8_pc_gui.py                 # Hafta 8: F05 etkileşimli Tkinter Masaüstü PC GUI & --headless-smoke testi
│   ├── evaluate_week9_acceptance_and_stress.py # Hafta 9: Eşzamanlı F01–F05 / Q01–Q02 kabul kapısı, 8-senaryolu stres bataryası ve Tk render ölçümü
│   ├── launch_week9_pc_gui.py                 # Hafta 9: Giydirilmiş PC GUI v2 (4-grup/6 hazır seri, 3-motor sekmesi, çift-eksenli stres)
│   ├── import_external_plant_data.py          # Harici açık erişimli kuraklık verisi (Wageningen NPEC Kinoa) & özel fotoğraf/video içe aktarıcı
│   └── build_final_report_pdf.py              # Hafta 10: Birleştirilmiş Final Teknik Raporu (MD -> A4 PDF) derleyicisi
├── tests/
│   ├── test_m01_pipeline.py        # M01 birim, şema dönüştürücü, ADR-01/02/03 ve Q02 dayanıklılık testleri
│   ├── test_m01_capraz_sinan.py    # [Sinan Kabak] M01 çapraz karanlık/bozuk/eşik sınır dayanıklılık testleri (12 test)
│   ├── test_m02_flow.py            # [Ahmet Eren Aktaş] M02 akış ve güven haritası testleri
│   ├── test_m02_synth.py           # [Ahmet Eren Aktaş] M02 sentetik büyüme üreteci testleri
│   ├── test_m02_week3.py           # [Ahmet Eren Aktaş] M02 Hafta 3 zor senaryo ve ekip arayüzü testleri
│   ├── test_m02_week5.py           # [Ahmet Eren Aktaş] M02 Hafta 5 arayüz ve kare aralığı testleri
│   ├── test_m02_week6.py           # [Ahmet Eren Aktaş] M02 Hafta 6 güven haritası ve adil karşılaştırma testleri
│   ├── test_m02_week7.py           # [Ahmet Eren Aktaş] M02 Hafta 7 toprak takası (bg_swap) testleri
│   ├── test_m02_week8.py           # [Ahmet Eren Aktaş] M02 Hafta 8 bileşen deneyi testleri
│   ├── test_m02_week9.py           # [Ahmet Eren Aktaş] M02 Hafta 9 KOMATSUNA gerçek veri testleri
│   ├── test_m02_week10.py          # [Ahmet Eren Aktaş] M02 Hafta 10 beklenmedik girdi (Q02) testleri
│   ├── test_m03_accuracy.py        # [Ahmet Eren Aktaş] M03 doğruluk çapraz testleri (18 test)
│   ├── test_m03_analyzer.py        # [Sinan Kabak] M03 KinematicAnalyzer sözleşme testleri
│   ├── test_m03_green.py           # [Sinan Kabak] M03 Green teoremi sınır akısı testleri
│   ├── test_m03_kinematics.py      # [Sinan Kabak] M03 diverjans, curl ve maskeli yumuşatma testleri
│   ├── test_m03_stres.py           # [Sinan Kabak] M03 kuraklık stres alarmı ve F1 testleri
│   ├── test_t_ver_01_simulator.py  # T-VER-01 2B/4B matematiksel diverjans, R01 ve M02 sözleşme testleri
│   ├── test_week5_mvp_pipeline.py  # Hafta 5: Uçtan uca MVP, Poligonal Green (>= %95) ve F05 determinizm testleri
│   ├── test_week6_r03_and_drought.py # Hafta 6: OPPD 1:1 tuval, R03 DIS/B3 örtüşme ve F04 (>=24sa) kuraklık testleri
│   ├── test_week7_r06_and_maize.py # Hafta 7: NGB mısır, R05 üst-raf hizalama, R06 örtüşme ve m03.stres çapraz testleri
│   ├── test_week8_ablation_and_gui.py # Hafta 8: Tablo 6.2 ablasyon, ChronoRoot NIR, Tip-1..4 ve F05 PC GUI testleri
│   ├── test_week9_gui_and_acceptance.py # Hafta 9: PC GUI v2, uçtan uca Tk çizim, 8-senaryolu stres, M01 yalıtım & F01–Q02 kabul
│   └── test_external_validation.py    # Harici fotoğraf/video içe aktarma, otomatik Δt, günlük kuraklık & arka plan Tk işçi testleri
├── data/
│   └── splits/                     # Benchmark grupları için sızıntısız Plant-ID manifestoları (JSON)
└── docs/
    ├── Hafta1_Problem_Gereksinim_ve_Veri_Hatti.md
    ├── Hafta3_Mimari_ve_ADR_Kararlari.md
    ├── Hafta5_Uctan_Uca_MVP_ve_Ara_Savunma_Raporu.md
    ├── Hafta6_Alternatif_Akis_R03_ve_Kuraklik_Stres_Hatti.md
    ├── Hafta7_R06_Kanopi_Doygunlugu_ve_Gercek_Misir_Dogrulamasi.md
    ├── Hafta7_8_Bireysel_Ilerleme_Raporu_AhmedTahaOzpinar.md
    ├── Hafta8_Ablasyon_Hata_Analizi_ve_Masaustu_Arayuz_Raporu.md
    ├── Hafta9_Etkilesimli_GUI_Kabul_ve_Stres_Testi_Raporu.md
    ├── Final_Rapor_M01_Dogrulama_ve_GUI_AhmedTahaOzpinar.md
    ├── Hafta10_M01_ve_Sistem_Final_Savunma_Notlari_AhmedTahaOzpinar.md
    ├── Final_Rapor_M02_ve_Deneyler_AhmetEren.md
    ├── Hafta10_M02_Final_Savunma_Notlari_AhmetEren.md
    ├── Hafta2-8_M03_Kinematik_ve_Stres_Alarmi_SinanKabak.md
    ├── Birlestirilmis_Final_Teknik_Raporu.md
    ├── gorseller_final/
    └── gorseller_sinan/
```

---

## Hızlı Başlangıç ve Doğrulama Komutları

### 1. Sanal Ortam Kurulumu (Windows PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
```

### 2. Tüm Birim ve Doğrulama Testlerini Çalıştırma
```powershell
.\.venv\Scripts\pytest.exe
```

### 3. Benchmark Şeması, Yerel Doğrulama ve %60/%20/%20 Plant-ID Split Üretimi
*(OneDrive dizinini şişirmeden 4 veri grubunun `data/splits/*.json` manifestolarını ve örnek dizilerini üretip doğrular)*
```powershell
.\.venv\Scripts\python.exe scripts/prepare_datasets.py --list
.\.venv\Scripts\python.exe scripts/prepare_datasets.py --generate-sample
.\.venv\Scripts\python.exe scripts/prepare_datasets.py --verify data/processed/sample_aberystwyth --expected-dt 0.25
.\.venv\Scripts\python.exe scripts/prepare_datasets.py --verify data/processed/sample_oppd_unl --expected-dt 24.0
```
> **Not (Büyük Benchmark Veri Setleri):** Aberystwyth (~3.6 GB), KOMATSUNA (~1.5 GB), OPPD/UNL-CPPD (~2.4 GB) veya ChronoRoot 2.0 (~1.8 GB) arşivlerini indirip standart şemaya dönüştürürken OneDrive senkronizasyonunu etkilememek için yerel bir klasör hedefleyin:
> ```powershell
> .\.venv\Scripts\python.exe scripts/prepare_datasets.py --download komatsuna --raw-dir C:\Datasets\raw
> .\.venv\Scripts\python.exe scripts/prepare_datasets.py --convert komatsuna --input-dir C:\Datasets\raw\komatsuna --out-dir C:\Datasets
> ```

### 4. Hafta 1 MVP: Merkez-Odaklı Sentetik Büyüme Simülatörü (`T-VER-01`)
```powershell
# Tam 500 çiftlik analitik WLS ve referans Farnebäck doğrulama raporu (outputs/t_ver_01_summary/t_ver_01_report.json):
.\.venv\Scripts\python.exe scripts/generate_synthetic_benchmark.py --num-pairs 500 --verify-baseline

# Gerçek yaprak görüntüleri (standart şema klasörü) üzerinden sentetik bükülme üretimi:
.\.venv\Scripts\python.exe scripts/generate_synthetic_benchmark.py --real-dir data/processed/sample_aberystwyth --num-pairs 500 --verify-baseline

# 500 çiftlik görüntü ve .npy GT akış haritalarını diske kaydetmek için:
.\.venv\Scripts\python.exe scripts/generate_synthetic_benchmark.py --num-pairs 500 --out-dir C:\Datasets\synthetic_500 --save-files
```

### 5. Hafta 2: Gerçek Veri `F01` Kabul Testi ve `M02` (`T-VER-01` & `R01`) Doğrulama Koşucusu
```powershell
# KOMATSUNA 4B RGB-D (300 gerçek kare) indirme, dönüştürme ve F01 (dev/val/test) mIoU doğrulaması:
.\.venv\Scripts\python.exe scripts/prepare_datasets.py --download komatsuna
.\.venv\Scripts\python.exe scripts/prepare_datasets.py --convert komatsuna
.\.venv\Scripts\python.exe scripts/evaluate_m01_real_benchmark.py --dataset-dir data/processed/komatsuna

# Gerçek KOMATSUNA yapraklarında M02 akış motorlarını (Farnebäck / TV-L1 / R01 Kontur-TPS) sınama:
.\.venv\Scripts\python.exe scripts/evaluate_m02_verification.py --real-dir data/processed/komatsuna --num-pairs 60 --include-tvl1 --include-r01-tps
```

### 6. Hafta 3: Gerçek Aberystwyth Tepsi Kırpma, `ADR-01` (`>= %40`), `R05` ECC ve `R02` `SNR` Kanıtları
```powershell
# Zenodo HTTP-Range ile gerçek PSI_Tray031 tepsi + RGBA GT maske alt kümesini indirip 20 saksıya kırpma:
.\.venv\Scripts\python.exe scripts/prepare_datasets.py --download aberystwyth
.\.venv\Scripts\python.exe scripts/prepare_datasets.py --convert aberystwyth
.\.venv\Scripts\python.exe scripts/evaluate_m01_real_benchmark.py --dataset-dir data/processed/aberystwyth --split-manifest data/splits/aberystwyth_20pots_split.json --expected-dt 0.25 --out-report outputs/m01_week3_adr/aberystwyth_f01_report.json

# ADR-01 sınır ablasyonu, R05 ECC titreme bastırma ve R02/ADR-02 SNR kanıt raporu:
.\.venv\Scripts\python.exe scripts/evaluate_m01_week3_adr_proofs.py
```

### 7. Hafta 4: 4B (`RGB-D`) Lagrangian Zaman Serisi, `ADR-03` Derinlik Çıpalama ve `T-VER-01-4D` Doğrulaması
```powershell
# Gerçek KOMATSUNA 10 günlük (300 kare, dt=4 sa) 4B sirkadiyen büyüme serisi + T-VER-01-4D perspektif/eğim doğrulaması:
.\.venv\Scripts\python.exe scripts/evaluate_week4_4d_komatsuna.py
```

### 8. Hafta 5 (Ara Savunma MVP): Tek Komutlu `M01 -> M02 -> M03 -> M04` Uçtan Uca Boru Hattı
```powershell
# Gerçek KOMATSUNA (RGB-D) ve Aberystwyth (RGB) serilerinden 4B diverjans ısı haritası,
# B-spline/poligonal Green teoremi sınır akısı (>= %95), 24sa eş-faz eğrisi, F05 SHA-256 ve Q01 HD raporu:
.\.venv\Scripts\python.exe scripts/run_week5_mvp.py
```

### 9. Hafta 6: `Yöntem A` vs `Yöntem B / R03` Adil Karşılaştırması, Gerçek `OPPD` ve `F04` Erken Stres Doğrulaması
```powershell
# Zenodo 7501825 (OPPD) üzerinden gerçek G1 (Ideal) & G2 (Drought) zaman serilerini HTTP-Range ile indirip 1:1 tuvale dönüştürme:
.\.venv\Scripts\python.exe scripts/prepare_datasets.py --download oppd_unl
.\.venv\Scripts\python.exe scripts/prepare_datasets.py --convert oppd_unl
.\.venv\Scripts\python.exe scripts/prepare_datasets.py --verify data/processed/oppd_unl --expected-dt 24.0

# Ayrılmış test bölmesinde %95 Bootstrap GA ile Yöntem A vs Yöntem B/R03 (DIS & C-Planı) karşılaştırması,
# B3 örtüşme analizi, F04 (>= 24sa erken tespit, F1 >= 0.88) ve UNL-CPPD (0°+90° yan sarkma) doğrulaması:
.\.venv\Scripts\python.exe scripts/evaluate_week6_raft_r03_and_drought.py
```

### 10. Hafta 7: Gerçek Zenodo `10991581` Yan-Görünüm Mısır Hattı, `R06` Kanopi Doygunluğu ve `PR #5 / PR #6` Çapraz Doğrulaması
```powershell
# Zenodo 10991581 (Trial001, 4 mısır x 10 gün, NGB yan-görünüm) HTTP-Range ile indirip standart M01 şemasına dönüştürme:
.\.venv\Scripts\python.exe scripts/prepare_datasets.py --download maize_sideview
.\.venv\Scripts\python.exe scripts/prepare_datasets.py --verify data/processed/maize_sideview_real --expected-dt 24.0

# R06 yoğun örtüşme/kanopi doygunluğu, gerçek Aberystwyth bileşen merdiveni ve gerçek mısır erken stres doğrulaması:
.\.venv\Scripts\python.exe scripts/evaluate_week7_r06_and_real_maize.py
```

### 11. Hafta 8: Tablo 6.2 Ablasyon (`EXP-0`, `ABL-1..4`), 4 Veri Grubu Çapraz Genelleme, `Tip-1..4` Hata Analizi ve `F05` Masaüstü PC GUI
```powershell
# Tablo 6.2 tam kontrollü ablasyon, ChronoRoot NIR dahil 4-grup sıfır-ayar genelleme, Tip-1..4 kök neden ve F05 CLI-GUI eşliği:
.\.venv\Scripts\python.exe scripts/evaluate_week8_ablation_and_errors.py

# Etkileşimli Tkinter Masaüstü PC GUI uygulamasını başlatma (veya --headless-smoke ile CLI/CI duman testi):
.\.venv\Scripts\python.exe scripts/launch_week8_pc_gui.py
.\.venv\Scripts\python.exe scripts/launch_week8_pc_gui.py --headless-smoke
```

### 12. Hafta 9: Giydirilmiş Masaüstü PC GUI v2, Uçtan Uca `Tkinter` Çizim Ölçümü, 8-Senaryolu Stres Bataryası ve Eşzamanlı `F01–Q02` Kabul Doğrulaması
```powershell
# Eşzamanlı F01–F05 & Q01–Q02 kabul kapısı, 3-motor & 4-grup SHA-256 eşliği, uçtan uca Tk çizim ölçümü (PIL & PPM P6),
# 8-senaryolu beklenmedik girdi stres bataryası ve Ekip M01–M04 sözleşme duman testi:
.\.venv\Scripts\python.exe scripts/evaluate_week9_acceptance_and_stress.py

# Giydirilmiş minimalist PC GUI v2 uygulamasını başlatma (4 benchmark grubu + 2-fazlı NPEC Kinoa + Sağlıklı Kontrol + Fittonia canlanma hazır serileri):
.\.venv\Scripts\python.exe scripts/launch_week9_pc_gui.py
.\.venv\Scripts\python.exe scripts/launch_week9_pc_gui.py --headless-smoke
```

### 13. Harici (Dışarıdan) Gerçek Kuraklık & Canlanma Verileri (2-Fazlı Wageningen NPEC Kinoa + Wikimedia *Fittonia*) ve Özel Fotoğraf/Video Testi
```powershell
# 1) Projedeki 4 benchmark grubundan bağımsız 24 günlük 2-fazlı Wageningen NPEC Kinoa (23 Ara – 15 Oca: Faz 1 sağlıklı büyüme → Faz 2 kuruma + hiç kurumayan kontrol)
#    ve Wikimedia Commons Fittonia albivenis (3.5 sa sulama sonrası canlanma) serilerini indirip doğrulama ve görsel kanıt üretme:
.\.venv\Scripts\python.exe scripts/import_external_plant_data.py --fetch-npec-quinoa

# 2) İndirilen 2-fazlı kuraklık, hiç kurumayan kontrol ve sulama canlanma serilerini PC GUI v2'de inceleme:
.\.venv\Scripts\python.exe scripts/launch_week9_pc_gui.py

# 3) Kendi çektiğiniz ham .jpg/.png klasörünü veya .mp4/.webm/.ogv/.avi time-lapse videosunu standart M01 şemasına aktarma:
.\.venv\Scripts\python.exe scripts/import_external_plant_data.py --input C:\Yol\bitki_fotolari --out-dir data/processed/external_custom/bitki_01 --dt-hours 2.0 --run-check
```

### 14. Hafta 10: Birleştirilmiş Final Teknik Raporu PDF Derleme (`12–18` Sayfa)
```powershell
# docs/Birlestirilmis_Final_Teknik_Raporu.md + görsellerden Birlestirilmis_Final_Teknik_Raporu.pdf üretme:
.\.venv\Scripts\python.exe scripts/build_final_report_pdf.py
```

---

## Git ve Trello Çalışma Kuralları
1. Her commit mesajında ilgili Trello kart numarasını belirtin (ör. `#12 M01 Plant-ID ayrık bölme eklendi`).
2. AI yardımıyla yazılan veya düzenlenen kod commit'lerinin başına `[AI]` ekleyin (ör. `[AI] #14 T-VER-01 sentetik bükülme simülatörü eklendi`).
3. Modüller arası veri aktarımında yalnızca `src/common/contracts.py` içindeki veri sınıflarını (`RawFramePair`, `M01Output`, `M02Output`, `M03Output`) kullanın.
