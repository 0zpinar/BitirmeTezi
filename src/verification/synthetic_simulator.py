"""Merkez-Odaklı Sentetik Büyüme Simülatörü ve T-VER-01 Doğrulama Paketi.

Sorumlu Ekip Üyesi: Ahmed Taha Özpınar (Hafta 1 MVP Adım 1 & M02 Çapraz Doğrulama Görevi)
Kapsanan Bölümler:
    - Bölüm 2.2 Adım 3 & Bölüm 5.1 Adım 1 (Hafta 1):
      Yaprak kütle merkezi x_c = (x_c, y_c) etrafında alansal %2, %5, %10 radyal büyüme
      (div V = 2*alpha in {0.02, 0.05, 0.10}; alpha in {0.01, 0.025, 0.05}),
      4°-5° düzlem içi/dışı eğilme ve gama parlaklık değişimi.
    - Bölüm 5.2 (Verification):
      x' = x_c + (1 + alpha)(x - x_c) => d(x, y) = (alpha*(x - x_c), alpha*(y - y_c)) [px],
      analitik diverjans div V = 2*alpha (bağıl MAE <= %5.0 kabul kriteri).
    - Bölüm 3.1 & 6.1 (F02, F03):
      EPE (End-Point Error <= 1.25 px birleşik, <= 0.20 px saf alt-piksel büyüme ve
      sıfır-akışa göre >= %75 hata düşüşü) ve Bağıl Diverjans MAE (%) metrikleri.
"""

from __future__ import annotations

from dataclasses import dataclass
import cv2
import numpy as np


@dataclass(slots=True)
class SyntheticWarpParams:
    """Sentetik bükülme (Verification) dönüşüm parametreleri."""

    alpha: float = 0.025                  # Doğrusal radyal ölçek katsayısı (alansal div V = 2*alpha = 0.05)
    rotation_deg: float = 0.0             # Düzlem içi dönme açısı [derece] (ör. 4.0 - 5.0)
    tilt_deg: float = 0.0                 # Düzlem dışı eğilme açısı [derece] (perspektif + cos(theta) daralması)
    gamma: float = 1.0                    # Yapay parlaklık gama bozulması (I' = I^gamma)
    brightness_offset: float = 0.0        # Ek parlaklık kayması [-0.1, 0.1]
    dt_hours: float = 1.0                 # Zaman adımı (varsayılan birim adım dt = 1.0 saat)
    composite_static_bg: bool = True      # True: yaprak durağan toprak üzerinde büyür; False: tüm düzlem bükülür

    @property
    def theoretical_divergence_2d(self) -> float:
        """Teorik 2B alansal genişleme hızı [saat^-1].

        Saf radyal büyümede (rotation=0, tilt=0, dt=1): tam olarak 2 * alpha döner.
        Genel düzlem içi dönme + eğilme altında merkezdeki analitik Jacobian izi (trace) döner.
        """
        phi = np.deg2rad(self.rotation_deg)
        theta = np.deg2rad(self.tilt_deg)
        s_x = (1.0 + self.alpha) * np.cos(phi) - 1.0
        s_y = (1.0 + self.alpha) * np.cos(phi) * np.cos(theta) - 1.0
        return float((s_x + s_y) / self.dt_hours)


@dataclass(slots=True)
class SyntheticPairSample:
    """T-VER-01 sentetik test çifti ve piksel bazlı kusursuz Ground-Truth etiketleri."""

    sample_id: str
    img_t: np.ndarray                # HxWx3 uint8 (RGB)
    img_t1: np.ndarray               # HxWx3 uint8 (RGB, bükülmüş + gama uygulanmış)
    mask_t: np.ndarray               # HxW uint8 {0, 1}
    mask_t1: np.ndarray              # HxW uint8 {0, 1}
    centroid_xy: tuple[float, float] # (x_c, y_c) [px]
    gt_flow_px: np.ndarray           # HxWx2 float32: d_gt = (dx_gt, dy_gt) [px]
    gt_divergence: np.ndarray        # HxW float32: analitik div V_gt [saat^-1]
    homography_3x3: np.ndarray       # 3x3 float64 ileri dönüşüm matrisi (t -> t+1)
    params: SyntheticWarpParams


@dataclass(slots=True)
class VerificationMetrics:
    """F02 ve F03 Verification değerlendirme sonuçları."""

    epe_px: float
    zero_flow_epe_px: float
    epe_reduction_pct: float
    pred_mean_divergence: float
    gt_mean_divergence: float
    relative_divergence_mae_pct: float


@dataclass(slots=True)
class R01Diagnostics:
    """Rapor Bölüm 7 (Risk R01) & Bölüm 1.2: Yaprak içi dokusuzluk ve basamaklama tanı metrikleri."""

    center_div_mse: float
    edge_div_mse: float
    center_to_edge_error_ratio: float
    zero_velocity_center_ratio: float
    soil_leakage_mean_flow_px: float
    r01_triggered: bool


def compute_leaf_centroid(mask: np.ndarray) -> tuple[float, float]:
    """Yaprak maskesinin kütle merkezini x_c = (x_c, y_c) alt-piksel hassasiyetinde hesaplar."""
    ys, xs = np.nonzero(mask > 0)
    if xs.size == 0:
        h, w = mask.shape[:2]
        return float(w - 1) / 2.0, float(h - 1) / 2.0
    return float(np.mean(xs)), float(np.mean(ys))


def build_centered_homography(
    centroid_xy: tuple[float, float],
    params: SyntheticWarpParams,
    focal_length_px: float = 800.0,
) -> np.ndarray:
    """Yaprak kütle merkezi x_c = (x_c, y_c) etrafında 3x3 ileri dönüşüm matrisi H üretir.

    rotation_deg = 0 ve tilt_deg = 0 iken:
        x' = x_c + (1 + alpha)*(x - x_c)
        y' = y_c + (1 + alpha)*(y - y_c)
    olup sol-üst köşe (0, 0) kaynaklı küresel öteleme artefaktını sıfırlar (Bölüm 5.2).
    """
    xc, yc = centroid_xy
    scale = 1.0 + float(params.alpha)
    phi = np.deg2rad(float(params.rotation_deg))
    theta = np.deg2rad(float(params.tilt_deg))

    # Merkeze taşıma matrisleri
    t_to_origin = np.array([[1.0, 0.0, -xc], [0.0, 1.0, -yc], [0.0, 0.0, 1.0]], dtype=np.float64)
    t_back = np.array([[1.0, 0.0, xc], [0.0, 1.0, yc], [0.0, 0.0, 1.0]], dtype=np.float64)

    # Radyal ölçekleme + düzlem içi dönme
    c_p, s_p = float(np.cos(phi)), float(np.sin(phi))
    r_inplane = np.array(
        [[scale * c_p, -scale * s_p, 0.0], [scale * s_p, scale * c_p, 0.0], [0.0, 0.0, 1.0]],
        dtype=np.float64,
    )

    # Düzlem dışı X-ekseni etrafında eğilme (pinhole perspektif + cos(theta) daralması)
    c_t, s_t = float(np.cos(theta)), float(np.sin(theta))
    p_tilt = np.array(
        [
            [1.0, 0.0, 0.0],
            [0.0, c_t, 0.0],
            [0.0, -s_t / focal_length_px, 1.0],
        ],
        dtype=np.float64,
    )

    h_mat = t_back @ p_tilt @ r_inplane @ t_to_origin
    return h_mat / h_mat[2, 2]


def create_synthetic_rosette_base(
    height: int = 380,
    width: int = 380,
    seed: int = 42,
) -> tuple[np.ndarray, np.ndarray]:
    """Gerçek veri seti indirilmeden de T-VER-01 testlerini koşturabilen zengin dokulu rozet üreteci.

    Returns:
        rgb_img: HxWx3 uint8 RGB (granüllü saksı toprağı + damarlı rozet yaprakları).
        gt_mask: HxW uint8 {0, 1} ikili yaprak maskesi.
    """
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)

    # Arka plan: Çok-frekanslı doğal toprak dokusu
    fine_noise = rng.normal(0.0, 10.0, size=(height, width)).astype(np.float32)
    coarse_noise = cv2.GaussianBlur(
        rng.normal(0.0, 22.0, size=(height, width)).astype(np.float32), (0, 0), sigmaX=7.0
    )
    soil_tex = fine_noise + coarse_noise
    r_bg = np.clip(86.0 + soil_tex, 30, 145)
    g_bg = np.clip(64.0 + 0.85 * soil_tex, 22, 118)
    b_bg = np.clip(48.0 + 0.75 * soil_tex, 16, 98)
    rgb = np.stack([r_bg, g_bg, b_bg], axis=-1).astype(np.uint8)
    rgb = cv2.GaussianBlur(rgb, (3, 3), 0.6)

    mask = np.zeros((height, width), dtype=np.uint8)
    cx = width * 0.5 + float(rng.uniform(-8.0, 8.0))
    cy = height * 0.5 + float(rng.uniform(-8.0, 8.0))

    num_leaves = int(rng.integers(6, 9))
    base_angle = float(rng.uniform(0.0, 360.0))
    radius_scale = min(height, width) / 380.0

    for idx in range(num_leaves):
        ang_deg = base_angle + idx * (360.0 / num_leaves) + float(rng.uniform(-10.0, 10.0))
        ang_rad = np.deg2rad(ang_deg)
        petiole_len = float(rng.uniform(46.0, 68.0)) * radius_scale
        lx = cx + petiole_len * np.cos(ang_rad)
        ly = cy + petiole_len * np.sin(ang_rad)
        major = max(12, int(round(float(rng.uniform(36.0, 48.0)) * radius_scale)))
        minor = max(8, int(round(float(rng.uniform(22.0, 30.0)) * radius_scale)))

        leaf_canvas = np.zeros((height, width), dtype=np.uint8)
        cv2.ellipse(
            leaf_canvas,
            (int(round(lx)), int(round(ly))),
            (major, minor),
            ang_deg,
            0,
            360,
            1,
            -1,
        )
        # Petiyol (yaprak sapı) bağlantısı
        cv2.line(
            leaf_canvas,
            (int(round(cx)), int(round(cy))),
            (int(round(lx)), int(round(ly))),
            1,
            thickness=max(3, int(round(6 * radius_scale))),
        )
        mask = np.maximum(mask, leaf_canvas)

        # Yaprak içi damar + hücre dokusu (optik akışın takip edebileceği gerçekçi mikro-doku)
        in_leaf = leaf_canvas > 0
        u_coord = (xx - lx) * np.cos(ang_rad) + (yy - ly) * np.sin(ang_rad)
        v_coord = -(xx - lx) * np.sin(ang_rad) + (yy - ly) * np.cos(ang_rad)
        midrib = np.exp(-(v_coord**2) / (2.0 * (2.2 * radius_scale + 0.5) ** 2)) * 28.0
        lateral_veins = 11.0 * np.cos(0.42 * u_coord - 0.32 * np.abs(v_coord))
        micro_cell = cv2.GaussianBlur(
            rng.normal(0.0, 9.0, size=(height, width)).astype(np.float32), (3, 3), 0.8
        )

        g_leaf = np.clip(142.0 + midrib + lateral_veins + micro_cell, 85, 228)
        r_leaf = np.clip(58.0 + 0.55 * midrib + 0.35 * lateral_veins + 0.6 * micro_cell, 25, 130)
        b_leaf = np.clip(42.0 + 0.30 * midrib + 0.25 * lateral_veins + 0.5 * micro_cell, 15, 95)

        rgb[..., 0][in_leaf] = r_leaf[in_leaf].astype(np.uint8)
        rgb[..., 1][in_leaf] = g_leaf[in_leaf].astype(np.uint8)
        rgb[..., 2][in_leaf] = b_leaf[in_leaf].astype(np.uint8)

    return rgb, mask


def generate_synthetic_pair(
    img_t: np.ndarray,
    mask_t: np.ndarray,
    params: SyntheticWarpParams,
    sample_id: str = "syn_0000",
) -> SyntheticPairSample:
    """Gerçek veya sentetik yaprak karesinden analitik Ground-Truth akışlı test çifti üretir."""
    h, w = img_t.shape[:2]
    bin_mask_t = (mask_t > 0).astype(np.uint8)
    centroid_xy = compute_leaf_centroid(bin_mask_t)
    h_mat = build_centered_homography(centroid_xy, params)
    h_inv = np.linalg.inv(h_mat)

    # 1. Her (x, y) pikseli için analitik ileri yer değiştirme d_gt(x, y) = x' - x
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    denom = h_mat[2, 0] * xx + h_mat[2, 1] * yy + h_mat[2, 2]
    x_prime = (h_mat[0, 0] * xx + h_mat[0, 1] * yy + h_mat[0, 2]) / denom
    y_prime = (h_mat[1, 0] * xx + h_mat[1, 1] * yy + h_mat[1, 2]) / denom

    dx_full = (x_prime - xx).astype(np.float32)
    dy_full = (y_prime - yy).astype(np.float32)

    # Analitik Jacobian üzerinden piksel bazlı gerçek diverjans haritası (du/dx + dv/dy) / dt
    du_dx = (
        (h_mat[0, 0] * denom - (h_mat[0, 0] * xx + h_mat[0, 1] * yy + h_mat[0, 2]) * h_mat[2, 0])
        / (denom**2)
        - 1.0
    )
    dv_dy = (
        (h_mat[1, 1] * denom - (h_mat[1, 0] * xx + h_mat[1, 1] * yy + h_mat[1, 2]) * h_mat[2, 1])
        / (denom**2)
        - 1.0
    )
    div_full = ((du_dx + dv_dy) / params.dt_hours).astype(np.float32)

    # 2. Ters eşleme (Inverse Warping) ile deliksiz alt-piksel I_{t+1} üretimi
    denom_inv = h_inv[2, 0] * xx + h_inv[2, 1] * yy + h_inv[2, 2]
    map_x = ((h_inv[0, 0] * xx + h_inv[0, 1] * yy + h_inv[0, 2]) / denom_inv).astype(np.float32)
    map_y = ((h_inv[1, 0] * xx + h_inv[1, 1] * yy + h_inv[1, 2]) / denom_inv).astype(np.float32)

    warped_img = cv2.remap(
        img_t.astype(np.float32),
        map_x,
        map_y,
        interpolation=cv2.INTER_LANCZOS4,
        borderMode=cv2.BORDER_REFLECT_101,
    )
    warped_mask_f = cv2.remap(
        bin_mask_t.astype(np.float32),
        map_x,
        map_y,
        interpolation=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=0.0,
    )
    bin_mask_t1 = (warped_mask_f >= 0.5).astype(np.uint8)

    if params.composite_static_bg:
        # Gerçekçi mod: Yaprak durağan toprak arka planı üzerinde büyür/eğilir
        alpha_matte = cv2.GaussianBlur(warped_mask_f, (3, 3), 0.6)[..., None]
        composed = alpha_matte * warped_img + (1.0 - alpha_matte) * img_t.astype(np.float32)
        gt_flow = np.zeros((h, w, 2), dtype=np.float32)
        gt_flow[..., 0][bin_mask_t > 0] = dx_full[bin_mask_t > 0]
        gt_flow[..., 1][bin_mask_t > 0] = dy_full[bin_mask_t > 0]
        gt_div = np.where(bin_mask_t > 0, div_full, 0.0).astype(np.float32)
    else:
        # Saf analitik tam-düzlem modu (sınır süreksizliği olmadan türev/akış kalibrasyonu)
        composed = warped_img
        gt_flow = np.stack([dx_full, dy_full], axis=-1)
        gt_div = div_full

    # 3. Yapay gama ve parlaklık bozulması
    norm_01 = np.clip(composed / 255.0, 0.0, 1.0)
    if not np.isclose(params.gamma, 1.0) or not np.isclose(params.brightness_offset, 0.0):
        norm_01 = np.clip(np.power(np.clip(norm_01, 1e-5, 1.0), params.gamma) + params.brightness_offset, 0.0, 1.0)
    img_t1_u8 = np.clip(np.round(norm_01 * 255.0), 0, 255).astype(np.uint8)

    return SyntheticPairSample(
        sample_id=sample_id,
        img_t=img_t.copy(),
        img_t1=img_t1_u8,
        mask_t=bin_mask_t,
        mask_t1=bin_mask_t1,
        centroid_xy=centroid_xy,
        gt_flow_px=gt_flow,
        gt_divergence=gt_div,
        homography_3x3=h_mat,
        params=params,
    )


def compute_divergence_scharr(flow_px: np.ndarray, dt_hours: float = 1.0) -> np.ndarray:
    """Bölüm 3.2: Dönme değişmezliği sağlayan 3x3 Scharr türev çekirdekleri ile 2B diverjans."""
    u = flow_px[..., 0].astype(np.float32) / float(dt_hours)
    v = flow_px[..., 1].astype(np.float32) / float(dt_hours)
    # OpenCV Scharr çekirdek toplam ağırlığı 32 olduğundan scale=1/32 ile gerçek kısmi türev elde edilir
    du_dx = cv2.Scharr(u, cv2.CV_32F, 1, 0, scale=1.0 / 32.0)
    dv_dy = cv2.Scharr(v, cv2.CV_32F, 0, 1, scale=1.0 / 32.0)
    return du_dx + dv_dy


def compute_divergence_wls_affine(
    flow_px: np.ndarray,
    roi_mask: np.ndarray,
    weights: np.ndarray | None = None,
    dt_hours: float = 1.0,
) -> float:
    """ADR-04: Yaprak ROI üzerinde Ağırlıklı En Küçük Kareler (WLS) Afin Hız Gradyanı (u = a1*x + b1*y + c1).

    TV-L1 basamaklama (staircasing) ve kenar sıçraması gürültüsünü bastırarak kararlı skaler
    diverjans tahmini (a1 + b2) döndürür.
    """
    ys, xs = np.nonzero(roi_mask > 0)
    if xs.size < 6:
        return 0.0

    u_vec = flow_px[..., 0][ys, xs].astype(np.float64) / float(dt_hours)
    v_vec = flow_px[..., 1][ys, xs].astype(np.float64) / float(dt_hours)

    # Sayısal kondisyon için merkezlenmiş koordinatlar
    x_c = xs.astype(np.float64) - float(np.mean(xs))
    y_c = ys.astype(np.float64) - float(np.mean(ys))
    design = np.column_stack([x_c, y_c, np.ones_like(x_c)])

    if weights is not None:
        w_vec = np.clip(weights[ys, xs].astype(np.float64), 1e-4, None)
        sqrt_w = np.sqrt(w_vec)[:, None]
        a_mat = design * sqrt_w
        sol_u, _, _, _ = np.linalg.lstsq(a_mat, u_vec * sqrt_w[:, 0], rcond=None)
        sol_v, _, _, _ = np.linalg.lstsq(a_mat, v_vec * sqrt_w[:, 0], rcond=None)
    else:
        sol_u, _, _, _ = np.linalg.lstsq(design, u_vec, rcond=None)
        sol_v, _, _, _ = np.linalg.lstsq(design, v_vec, rcond=None)

    a1 = float(sol_u[0])  # du/dx
    b2 = float(sol_v[1])  # dv/dy
    return a1 + b2


def evaluate_flow_prediction(
    pred_flow_px: np.ndarray,
    sample: SyntheticPairSample,
    erode_border_px: int = 3,
    use_wls_divergence: bool = True,
    confidence_map: np.ndarray | None = None,
) -> VerificationMetrics:
    """T-VER-01 & F02/F03: Tahmin edilen optik akışın EPE ve Bağıl Diverjans MAE (%) başarımını ölçer."""
    eval_mask = sample.mask_t.astype(np.uint8)
    if erode_border_px > 0:
        kernel = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE, (2 * erode_border_px + 1, 2 * erode_border_px + 1)
        )
        eroded = cv2.erode(eval_mask, kernel, iterations=1)
        if np.count_nonzero(eroded) >= 16:
            eval_mask = eroded

    valid = eval_mask > 0
    diff = pred_flow_px.astype(np.float32) - sample.gt_flow_px.astype(np.float32)
    epe_map = np.hypot(diff[..., 0], diff[..., 1])
    zero_epe_map = np.hypot(sample.gt_flow_px[..., 0], sample.gt_flow_px[..., 1])

    epe_px = float(np.mean(epe_map[valid]))
    zero_epe_px = float(np.mean(zero_epe_map[valid]))
    reduction_pct = (
        (1.0 - epe_px / zero_epe_px) * 100.0 if zero_epe_px > 1e-6 else 100.0
    )

    gt_div = float(np.mean(sample.gt_divergence[valid]))
    if use_wls_divergence:
        gray = cv2.cvtColor(sample.img_t, cv2.COLOR_RGB2GRAY).astype(np.float32)
        gx = cv2.Scharr(gray, cv2.CV_32F, 1, 0, scale=1.0 / 32.0)
        gy = cv2.Scharr(gray, cv2.CV_32F, 0, 1, scale=1.0 / 32.0)
        grad_mag = np.hypot(gx, gy) + 1.0  # ADR-04: w = ||grad I||_2 * C(x, y)
        if confidence_map is not None and confidence_map.shape == eval_mask.shape:
            grad_mag = grad_mag * np.clip(confidence_map.astype(np.float32), 0.05, 1.0)
        pred_div = compute_divergence_wls_affine(
            pred_flow_px, eval_mask, weights=grad_mag, dt_hours=sample.params.dt_hours
        )
    else:
        div_map = compute_divergence_scharr(pred_flow_px, dt_hours=sample.params.dt_hours)
        pred_div = float(np.mean(div_map[valid]))

    rel_mae_pct = abs(pred_div - gt_div) / max(abs(gt_div), 1e-6) * 100.0

    return VerificationMetrics(
        epe_px=epe_px,
        zero_flow_epe_px=zero_epe_px,
        epe_reduction_pct=reduction_pct,
        pred_mean_divergence=pred_div,
        gt_mean_divergence=gt_div,
        relative_divergence_mae_pct=rel_mae_pct,
    )


def analyze_r01_aperture_staircasing(
    pred_flow_px: np.ndarray,
    sample: SyntheticPairSample,
    boundary_exclude_px: float = 2.0,
    ratio_trigger_threshold: float = 3.0,
) -> R01Diagnostics:
    """Bölüm 7 Risk R01 Tetikleyicisi: Yaprak merkezi ile kenarı arasındaki diverjans hata oranını ölçer.

    Tetikleyici Kanıt (Rapor s. 12):
        Yaprak merkezindeki diverjans varyansının/hatasının kenarlara göre > 3 kat hatalı çıkması
        veya yaprak ortasında sıfır hız çıkması (Bölüm 1.2) durumunda B-Planı (TPS + WLS Afin) tetiklenir.
    """
    mask_u8 = (sample.mask_t > 0).astype(np.uint8)
    dist = cv2.distanceTransform(mask_u8, cv2.DIST_L2, 5)
    interior = dist >= boundary_exclude_px

    # Toprak (arka plan) sahte akış sızıntısı kontrolü (Bölüm 1.2 Başarısızlık Kriteri)
    soil_region = mask_u8 == 0
    flow_mag = np.hypot(pred_flow_px[..., 0], pred_flow_px[..., 1])
    soil_leak = float(np.mean(flow_mag[soil_region])) if np.any(soil_region) else 0.0

    if np.count_nonzero(interior) < 20:
        return R01Diagnostics(
            center_div_mse=0.0,
            edge_div_mse=0.0,
            center_to_edge_error_ratio=1.0,
            zero_velocity_center_ratio=0.0,
            soil_leakage_mean_flow_px=soil_leak,
            r01_triggered=False,
        )

    split_dist = float(np.median(dist[interior]))
    edge_zone = interior & (dist <= split_dist)
    center_zone = interior & (dist > split_dist)
    if np.count_nonzero(center_zone) < 8 or np.count_nonzero(edge_zone) < 8:
        center_zone = interior
        edge_zone = interior

    pred_div_map = compute_divergence_scharr(pred_flow_px, dt_hours=sample.params.dt_hours)
    sq_err = (pred_div_map - sample.gt_divergence) ** 2

    center_mse = float(np.mean(sq_err[center_zone]))
    edge_mse = float(np.mean(sq_err[edge_zone]))
    # Hem kusursuz sıfır-hata akışta (pay ve payda ~0) sahte tetiklemeyi önlemek için 1e-6 tabanı kullanılır
    ratio = (center_mse + 1e-6) / (edge_mse + 1e-6)

    gt_mag = np.hypot(sample.gt_flow_px[..., 0], sample.gt_flow_px[..., 1])
    moving_center = center_zone & (gt_mag > 0.10)
    if np.count_nonzero(moving_center) > 0:
        zero_vel_ratio = float(np.mean(flow_mag[moving_center] < 0.05 * gt_mag[moving_center]))
    else:
        zero_vel_ratio = 0.0

    triggered = bool(ratio > ratio_trigger_threshold or zero_vel_ratio > 0.25)
    return R01Diagnostics(
        center_div_mse=center_mse,
        edge_div_mse=edge_mse,
        center_to_edge_error_ratio=float(ratio),
        zero_velocity_center_ratio=zero_vel_ratio,
        soil_leakage_mean_flow_px=soil_leak,
        r01_triggered=triggered,
    )


def build_benchmark_parameter_grid(num_pairs: int = 500, seed: int = 42) -> list[SyntheticWarpParams]:
    """Bölüm 2.2 Adım 3 & 5.1 Adım 1: 500 çiftlik sentetik doğrulama kümesi parametre dizisini üretir.

    %50 saf alt-piksel radyal büyüme (alpha in {0.01, 0.025, 0.05}) +
    %50 birleşik büyüme + 4°-5° düzlem içi/dışı eğilme ve gama bozulması.
    """
    rng = np.random.default_rng(seed)
    alphas = [0.01, 0.025, 0.05]  # div V = 2*alpha in {0.02, 0.05, 0.10}
    specs: list[SyntheticWarpParams] = []

    for i in range(num_pairs):
        alpha = float(alphas[i % len(alphas)])
        if i < num_pairs // 2:
            # Saf radyal büyüme alt kümesi (F02: EPE <= 0.20 px testi için)
            gamma = float(rng.choice([1.0, 0.92, 1.08]))
            specs.append(
                SyntheticWarpParams(
                    alpha=alpha,
                    rotation_deg=0.0,
                    tilt_deg=0.0,
                    gamma=gamma,
                    composite_static_bg=True,
                )
            )
        else:
            # Birleşik eğilme + dönme + büyüme + gama alt kümesi (F02: EPE <= 1.25 px testi için)
            sign_r = float(rng.choice([-1.0, 1.0]))
            rot = sign_r * float(rng.uniform(4.0, 5.0))
            tilt = float(rng.choice([0.0, 4.0, 4.5, 5.0]))
            gamma = float(rng.uniform(0.85, 1.20))
            specs.append(
                SyntheticWarpParams(
                    alpha=alpha,
                    rotation_deg=rot,
                    tilt_deg=tilt,
                    gamma=gamma,
                    composite_static_bg=True,
                )
            )
    return specs
