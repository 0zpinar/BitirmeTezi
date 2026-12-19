"""M01 çapraz testleri (Rapor 8.1: her üye başka bir üyenin modülüne test yazar).

Sinan Kabak, Ahmed Taha'nın M01 ön işleme modülü için karanlık ve bozuk kare testlerini yazar.
Ahmed'in kendi testleri (test_m01_pipeline.py, T-ROB-01) temel durumları kapsıyor; buradaki testler
onların kapsamadığı durumlara ve eşik sınırlarına bakar:
  - sadece İKİNCİ karenin karanlık olması, karanlık eşiğinin hemen altı / üstü (alacakaranlık kare atılmamalı)
  - Inf değer, boş görüntü, farklı boyutlu kare çifti, aşırı parlak (beyaz) kare
  - zaman farkının sıfır / negatif olması ve izin verilen en uzun aralık
  - yarım kalmış (kesik) JPEG dosyası, uzantısı yanlış ama içi sağlam dosya
Beklenen davranış (Q02): program çökmez, hatayı doğru koduyla ve açıklamasıyla bildirir.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

from common.contracts import RawFramePair
from common.errors import ERR_CORRUPT_INPUT, ERR_INVALID_FRAME, CorruptInputError, InvalidFrameError, PlantKinematicsError
from m01.preprocessing import M01Preprocessor
from m01.schema import safe_imread
from verification.synthetic_simulator import create_synthetic_rosette_base


def _kare():
    """Sağlam, orta parlaklıkta sentetik bitki karesi (ortalama parlaklık ~68)."""
    rgb, _ = create_synthetic_rosette_base(160, 160, seed=5)
    return rgb


def _isle(img_t, img_t1, dt=0.25):
    return M01Preprocessor().process(RawFramePair("aberystwyth", "p1", img_t, img_t1, 0.0, dt, 0.25))


def _karart(img, oran):
    return (img.astype(np.float32) * oran).astype(np.uint8)


# --- Karanlık kareler -------------------------------------------------------------------------

def test_sadece_ikinci_kare_karanliksa_reddedilir_ve_parlaklik_bildirilir():
    # Gece çekimi bazen çiftin sadece ikinci karesine denk gelir
    with pytest.raises(InvalidFrameError) as e:
        _isle(_kare(), np.zeros_like(_kare()))
    assert e.value.code == ERR_INVALID_FRAME
    assert e.value.details["mean_brightness_t1"] == 0.0     # hangi karenin karanlık olduğu anlaşılabiliyor
    assert e.value.details["mean_brightness_t"] > 15.0


def test_karanlik_esiginin_hemen_altindaki_kare_reddedilir():
    koyu = _karart(_kare(), 0.2)                             # ortalama parlaklık ~13 (< 15)
    with pytest.raises(InvalidFrameError):
        _isle(koyu, koyu)


def test_alacakaranlik_kare_yanlislikla_atilmaz():
    # Eşiğin biraz üstündeki loş kare (ortalama ~20) geçerli sayılmalı: veri boşuna kaybedilmemeli
    los = _karart(_kare(), 0.3)
    out = _isle(los, los)
    assert out.mask_t.any()


# --- Bozuk / geçersiz kareler -----------------------------------------------------------------

def test_inf_deger_bozuk_girdi_sayilir():
    img = _kare().astype(np.float32)
    img[5, 5, 1] = np.inf
    with pytest.raises(CorruptInputError) as e:
        _isle(img, img)
    assert e.value.code == ERR_CORRUPT_INPUT


def test_bos_goruntu_bozuk_girdi_sayilir():
    bos = np.zeros((0, 0, 3), np.uint8)
    with pytest.raises(CorruptInputError):
        _isle(bos, bos)


def test_ardisik_kare_boyutlari_farkliysa_hata_verir():
    # Kamera çözünürlüğü arada değişirse kareler karşılaştırılamaz
    with pytest.raises(PlantKinematicsError):
        _isle(_kare(), cv2.resize(_kare(), (120, 120)))


def test_asiri_parlak_beyaz_kare_reddedilir():
    # Aşırı pozlama: görüntü bembeyaz, bitki görünmüyor -> bitki alanı eşiğinin altında
    beyaz = np.full_like(_kare(), 255)
    with pytest.raises(InvalidFrameError):
        _isle(beyaz, beyaz)


# --- Zaman farkı ------------------------------------------------------------------------------

@pytest.mark.parametrize("dt", [0.0, -0.25])
def test_zaman_farki_sifir_veya_negatifse_reddedilir(dt):
    with pytest.raises(InvalidFrameError):
        _isle(_kare(), _kare(), dt=dt)


def test_izin_verilen_en_uzun_aralik_kabul_edilir():
    # Beklenen aralık 0,25 sa; en fazla 2 katı (0,5 sa) kabul ediliyor -> sınırın kendisi geçerli olmalı
    out = _isle(_kare(), _kare(), dt=0.5)
    assert out.mask_t.any()


# --- Bozuk dosyalar ---------------------------------------------------------------------------

def test_yarim_kalmis_jpeg_bozuk_dosya_sayilir(tmp_path: Path):
    # Kopyalama veya indirme yarıda kesilirse dosyanın sonu eksik kalır
    ok, kod = cv2.imencode(".jpg", _kare())
    bayt = kod.tobytes()
    yol = tmp_path / "yarim.jpg"
    yol.write_bytes(bayt[: len(bayt) // 2])
    with pytest.raises(CorruptInputError):
        safe_imread(yol)


def test_uzantisi_yanlis_ama_ici_saglam_dosya_okunur(tmp_path: Path):
    # Dosya adı .png ama içi JPEG: içerik sağlamsa okunabilmeli
    ok, kod = cv2.imencode(".jpg", _kare())
    yol = tmp_path / "aslinda_jpeg.png"
    yol.write_bytes(kod.tobytes())
    assert safe_imread(yol).shape == (160, 160, 3)


if __name__ == "__main__":
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
    raise SystemExit(pytest.main([__file__, "-v"]))