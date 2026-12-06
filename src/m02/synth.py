"""Yapay büyüme üreteci (M02, Hafta 1-2).

Bir yaprak fotoğrafını ve yaprak maskesini alır, yaprağı BİLİNEN bir oranda
büyüterek ikinci kareyi üretir. Her pikselin gerçek kayması (ground-truth optik
akış) ve gerçek diverjansı da kaydedilir; böylece Farnebäck / TV-L1 çıktısı
doğrudan doğru cevapla karşılaştırılabilir (raporda Doğrulama / F02, F03).

Kayma yönü: kare1 -> kare2. Kare1'deki x noktası kare2'de x + D(x) konumundadır.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict, field

import cv2
import numpy as np


@dataclass
class GrowthParams:
    scale: float = 1.05            # toplam alan değil, doğrusal ölçek (1.05 = %5)
    mode: str = "uniform"          # "uniform" | "nonuniform"
    nonuniform_strength: float = 0.5  # yerel büyüme oranındaki göreli değişim
    rotation_deg: float = 0.0      # yaprağın hafif dönmesi
    shake_px: tuple = (0.0, 0.0)   # kamera titremesi (tüm kare, dx, dy)
    brightness_gain: float = 1.0   # ışık değişimi (çarpan)
    noise_sigma: float = 0.0       # sensör gürültüsü (0-255 ölçeğinde)
    seed: int = 0
    center: tuple | None = None    # büyüme merkezi (x, y); None = maske ağırlık merkezi
    extra: dict = field(default_factory=dict)


@dataclass
class SynthPair:
    frame1: np.ndarray   # HxWx3 uint8
    frame2: np.ndarray   # HxWx3 uint8
    mask1: np.ndarray    # HxW bool
    mask2: np.ndarray    # HxW bool
    flow_gt: np.ndarray  # HxWx2 float32 (u, v) kare1 -> kare2
    div_gt: np.ndarray   # HxW float32, yaprak içindeki gerçek diverjans
    params: dict


def _smooth_field(shape, rng, sigma):
    f = rng.standard_normal(shape).astype(np.float32)
    f = cv2.GaussianBlur(f, (0, 0), sigma)
    f /= (np.abs(f).max() + 1e-8)
    return f  # [-1, 1]


def growth_displacement(shape, mask, p: GrowthParams) -> np.ndarray:
    """Kare1 ızgarasında büyüme kayma alanı D(x) (HxWx2), tüm görüntüde."""
    h, w = shape
    if p.center is None:
        ys, xs = np.nonzero(mask)
        cx, cy = xs.mean(), ys.mean()
    else:
        cx, cy = p.center
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rx, ry = xx - cx, yy - cy

    th = np.deg2rad(p.rotation_deg)
    c, s = np.cos(th), np.sin(th)

    if p.mode == "uniform":
        local_scale = np.full((h, w), p.scale, np.float32)
    elif p.mode == "nonuniform":
        rng = np.random.default_rng(p.seed + 7919)
        fld = _smooth_field((h, w), rng, sigma=max(h, w) / 8)
        local_scale = 1.0 + (p.scale - 1.0) * (1.0 + p.nonuniform_strength * fld)
    else:
        raise ValueError(f"bilinmeyen mod: {p.mode}")

    # y = c + R * s(x) * (x - c)
    nx = local_scale * (c * rx - s * ry)
    ny = local_scale * (s * rx + c * ry)
    # Alan tüm görüntüde düzgün tanımlı tutulur (ters dönüşüm kararlı olsun);
    # gerçek akışta arka plan sonradan sıfırlanır.
    return np.stack([nx - rx, ny - ry], axis=-1).astype(np.float32)


def _invert_and_sample(img, D, interp, iters=20):
    """y = x + D(x) ilişkisini sabit nokta iterasyonu ile tersine çevirir.
    Kare2'deki her y için kaynak x'i bulur ve img'yi oradan örnekler."""
    h, w = D.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    mx, my = xx.copy(), yy.copy()
    for _ in range(iters):
        dx = cv2.remap(D[..., 0], mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        dy = cv2.remap(D[..., 1], mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        mx, my = xx - dx, yy - dy
    return cv2.remap(img, mx, my, interp, borderMode=cv2.BORDER_REFLECT)


def make_pair(image: np.ndarray, mask: np.ndarray, p: GrowthParams,
              background: np.ndarray | None = None) -> SynthPair:
    """Tek bir yapay büyüme çifti üretir.

    image: HxWx3 uint8 (BGR), mask: HxW bool (yaprak=True).
    background: yaprak altındaki toprak görüntüsü; yoksa inpaint ile tahmin edilir.
    """
    mask = mask.astype(bool)
    h, w = mask.shape
    rng = np.random.default_rng(p.seed)

    if background is None:
        m = cv2.dilate(mask.astype(np.uint8) * 255, np.ones((7, 7), np.uint8))
        background = cv2.inpaint(image, m, 5, cv2.INPAINT_TELEA)

    D = growth_displacement((h, w), mask, p)

    # Büyümüş yaprak ve maskesi (kare2)
    leaf2 = _invert_and_sample(image, D, cv2.INTER_CUBIC)
    m2 = _invert_and_sample(mask.astype(np.float32), D, cv2.INTER_LINEAR)
    mask2 = m2 > 0.5
    a = np.clip(m2, 0, 1)[..., None]  # yumuşak kenar (anti-aliasing)
    frame2 = a * leaf2.astype(np.float32) + (1 - a) * background.astype(np.float32)

    frame1 = image.astype(np.float32)

    # Kamera titremesi: tüm kare2 kayar, gerçek akışa eklenir.
    sx, sy = p.shake_px
    flow = D.copy()
    flow[~mask] = 0.0  # arka plan hareket etmez
    if sx or sy:
        M = np.float32([[1, 0, sx], [0, 1, sy]])
        frame2 = cv2.warpAffine(frame2, M, (w, h), flags=cv2.INTER_CUBIC,
                                borderMode=cv2.BORDER_REFLECT)
        mask2 = cv2.warpAffine(mask2.astype(np.uint8), M, (w, h),
                               flags=cv2.INTER_NEAREST).astype(bool)
        flow[..., 0] += sx
        flow[..., 1] += sy

    # Işık değişimi ve gürültü
    frame2 = frame2 * p.brightness_gain
    if p.noise_sigma > 0:
        frame1 = frame1 + rng.normal(0, p.noise_sigma, frame1.shape)
        frame2 = frame2 + rng.normal(0, p.noise_sigma, frame2.shape)

    # Gerçek diverjans (∂u/∂x + ∂v/∂y), yalnızca yaprak içinde anlamlı
    du_dx = np.gradient(D[..., 0], axis=1)
    dv_dy = np.gradient(D[..., 1], axis=0)
    div = (du_dx + dv_dy).astype(np.float32)
    inner = cv2.erode(mask.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    div[~inner] = np.nan

    pd = asdict(p)
    return SynthPair(
        frame1=np.clip(frame1, 0, 255).astype(np.uint8),
        frame2=np.clip(frame2, 0, 255).astype(np.uint8),
        mask1=mask, mask2=mask2, flow_gt=flow, div_gt=div, params=pd,
    )


def save_pair(path, pair: SynthPair):
    np.savez_compressed(
        path, frame1=pair.frame1, frame2=pair.frame2, mask1=pair.mask1,
        mask2=pair.mask2, flow_gt=pair.flow_gt, div_gt=pair.div_gt,
        params=np.array(repr(pair.params)),
    )


def load_pair(path) -> SynthPair:
    d = np.load(path, allow_pickle=False)
    import ast
    return SynthPair(d["frame1"], d["frame2"], d["mask1"], d["mask2"],
                     d["flow_gt"], d["div_gt"], ast.literal_eval(str(d["params"])))
