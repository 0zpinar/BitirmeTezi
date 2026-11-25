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
├── src/
│   ├── common/                     # M01–M04 resmi veri sözleşmeleri ve hata kodları (ERR_INVALID_FRAME vb.)
│   │   ├── contracts.py
│   │   └── errors.py
│   ├── m01/                        # [Ahmed Taha Özpınar] Veri Hattı, ROI, Retinex/CLAHE ve ECC Hizalama
│   │   ├── splitter.py             # %60/%20/%20 Plant-ID Disjoint Split (Veri sızıntısı önleyici)
│   │   ├── schema.py               # Standart şema okuyucu/yazıcı + 24sa eş-faz (iso-phase) eşleştirici
│   │   ├── tray_cropper.py         # Aberystwyth 20-saksı kırpma + R05 ECC/ORB mikro-titreme telafisi
│   │   └── preprocessing.py        # ExG/LAB ROI, Tip-2 yosun eleme, ADR-01 erozyon, ışık normalizasyonu
│   ├── m02/                        # [Ahmet Eren Aktaş] Optik Akış Motoru soyut arayüzü (OpticalFlowEngineBase)
│   ├── m03/                        # [Sinan Kabak] Kinematik Türev & Stres Analizörü arayüzü
│   ├── m04/                        # [Sinan Kabak] Deney Raporlama & PC GUI arayüzü
│   └── verification/               # [Ahmed Taha Özpınar] Hafta 1 MVP: T-VER-01 Sentetik Büyüme Simülatörü
│       └── synthetic_simulator.py
├── scripts/
│   ├── prepare_datasets.py         # 4 benchmark grubu indirme, şema dönüştürme (--convert) ve doğrulama (--verify)
│   └── generate_synthetic_benchmark.py  # T-VER-01 sentetik test çifti üreteci (--real-dir ve 500 çift destekli)
├── tests/
│   ├── test_m01_pipeline.py        # M01 birim, şema dönüştürücü, gece boşluğu ve Q02 dayanıklılık testleri
│   └── test_t_ver_01_simulator.py  # T-VER-01 matematiksel diverjans, gerçek yaprak bükme ve M02 sözleşme testleri
├── data/
│   └── splits/                     # 4 benchmark grubu için sızıntısız %60/%20/%20 Plant-ID manifestoları (JSON)
└── docs/
    ├── Hafta1_Problem_Gereksinim_ve_Veri_Hatti.md
    └── Trello_Hafta1_Kartlari_AhmedTahaOzpinar.md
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

---

## Git ve Trello Çalışma Kuralları
1. Her commit mesajında ilgili Trello kart numarasını belirtin (ör. `#12 M01 Plant-ID ayrık bölme eklendi`).
2. AI yardımıyla yazılan veya düzenlenen kod commit'lerinin başına `[AI]` ekleyin (ör. `[AI] #14 T-VER-01 sentetik bükülme simülatörü eklendi`).
3. Modüller arası veri aktarımında yalnızca `src/common/contracts.py` içindeki veri sınıflarını (`RawFramePair`, `M01Output`, `M02Output`, `M03Output`) kullanın.
