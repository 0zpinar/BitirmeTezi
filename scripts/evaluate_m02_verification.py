"""Hafta 2 M02 Çapraz Doğrulama ve Ablasyon Ön-Testi CLI Aracı (T-VER-01 & R01).

Sorumlu: Ahmed Taha Özpınar (Ahmet Eren Aktaş'ın M02 Optik Akış modülü doğrulama sorumlusu)
Amaç:
    Gerçek yaprak kareleri (`--real-dir`) veya sentetik rozetler üzerinden üretilen 500 çiftlik
    T-VER-01 kümesinde OpticalFlowEngineBase uyumlu akış motorlarını sınar; M01 ışık normalizasyonunun
    akış hatasına (EPE) katkısını ve R01 (yaprak merkezi/kenarı varyans oranı > 3x) tetikleyicisini raporlar.

Kullanım:
    .venv\\Scripts\\python.exe scripts/evaluate_m02_verification.py ^
        --real-dir data/processed/komatsuna ^
        --num-pairs 500
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import cv2
import numpy as np
from scipy.interpolate import RBFInterpolator

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from common.contracts import M01Output, M02Output  # noqa: E402
from generate_synthetic_benchmark import load_real_leaf_pool  # type: ignore[import-not-found] # noqa: E402
from m02.base import OpticalFlowEngineBase  # noqa: E402
from verification.m02_harness import evaluate_m02_engine_on_samples  # noqa: E402
from verification.synthetic_simulator import (  # noqa: E402
    SyntheticPairSample,
    build_benchmark_parameter_grid,
    create_synthetic_rosette_base,
    generate_synthetic_pair,
)


class ReferenceFarnebackM02Engine(OpticalFlowEngineBase):
    """M01 normalize tensör + ADR-01 ROI maskeleme kullanan referans Farnebäck motoru."""

    method_name = "baseline_farneback"

    def compute_flow(self, preprocessed: M01Output) -> M02Output:
        g0 = np.clip(cv2.cvtColor(preprocessed.norm_img_t, cv2.COLOR_RGB2GRAY) * 255.0, 0, 255).astype(np.uint8)
        g1 = np.clip(cv2.cvtColor(preprocessed.norm_img_t1, cv2.COLOR_RGB2GRAY) * 255.0, 0, 255).astype(np.uint8)
        flow = cv2.calcOpticalFlowFarneback(
            g0,
            g1,
            None,
            pyr_scale=0.5,
            levels=4,
            winsize=21,
            iterations=5,
            poly_n=7,
            poly_sigma=1.5,
            flags=cv2.OPTFLOW_FARNEBACK_GAUSSIAN,
        ).astype(np.float32)

        # ADR-01: Toprak/arka plan piksellerini sıfırla
        flow[preprocessed.mask_t == 0] = 0.0
        vel = np.zeros((*g0.shape, 3), dtype=np.float32)
        vel[..., 0] = flow[..., 0] / preprocessed.dt_hours
        vel[..., 1] = flow[..., 1] / preprocessed.dt_hours
        return M02Output(
            plant_id=preprocessed.plant_id,
            displacement_px=flow,
            velocity_field=vel,
            confidence_map=preprocessed.eroded_mask_t.astype(np.float32),
            dt_hours=preprocessed.dt_hours,
            method="baseline_farneback",
        )


class ReferenceTVL1M02Engine(OpticalFlowEngineBase):
    """OpenCV DualTVL1 (opencv-contrib) referans varyasyonel motoru (Hafta 2 lambda_TV kalibrasyon referansı)."""

    method_name = "method_a_tvl1"

    def __init__(self, lambda_tv: float = 0.08, nscales: int = 4, warps: int = 4) -> None:
        self.lambda_tv = lambda_tv
        self.nscales = nscales
        self.warps = warps

    def compute_flow(self, preprocessed: M01Output) -> M02Output:
        g0 = np.clip(cv2.cvtColor(preprocessed.norm_img_t, cv2.COLOR_RGB2GRAY) * 255.0, 0, 255).astype(np.uint8)
        g1 = np.clip(cv2.cvtColor(preprocessed.norm_img_t1, cv2.COLOR_RGB2GRAY) * 255.0, 0, 255).astype(np.uint8)
        tvl1 = cv2.optflow.DualTVL1OpticalFlow_create(
            tau=0.25,
            lambda_=self.lambda_tv,
            theta=0.3,
            nscales=self.nscales,
            warps=self.warps,
            epsilon=0.01,
            innnerIterations=20,
            outerIterations=8,
            scaleStep=0.5,
            gamma=0.0,
            medianFiltering=3,
            useInitialFlow=False,
        )
        flow = tvl1.calc(g0, g1, None).astype(np.float32)
        flow[preprocessed.mask_t == 0] = 0.0
        vel = np.zeros((*g0.shape, 3), dtype=np.float32)
        vel[..., 0] = flow[..., 0] / preprocessed.dt_hours
        vel[..., 1] = flow[..., 1] / preprocessed.dt_hours
        return M02Output(
            plant_id=preprocessed.plant_id,
            displacement_px=flow,
            velocity_field=vel,
            confidence_map=preprocessed.eroded_mask_t.astype(np.float32),
            dt_hours=preprocessed.dt_hours,
            method="method_a_tvl1",
        )


class ReferenceContourTPSEngine(OpticalFlowEngineBase):
    """R01 B-Planı Referans Doğrulayıcısı: Kontur/Damar Alt-Piksel Eşleştirme + İnce Plaka Spline (TPS).

    Rapor Bölüm 7 (R01 B-Planı, s. 12):
        Yüksek gradyanlı yaprak sınırlarında ve damarlarında (Shi-Tomasi noktaları + İleri-Geri tutarlılık)
        alt-piksel yer değiştirme hesaplanıp dokusuz iç pikseller Thin-Plate Spline (TPS, degree=1 afin çekirdekli)
        ile basamaklamasız (staircasing-free) doldurulur.
    """

    method_name = "method_a_tvl1"

    def __init__(self, smoothing: float = 0.5) -> None:
        self.smoothing = smoothing

    def compute_flow(self, preprocessed: M01Output) -> M02Output:
        g0 = np.clip(cv2.cvtColor(preprocessed.norm_img_t, cv2.COLOR_RGB2GRAY) * 255.0, 0, 255).astype(np.uint8)
        g1 = np.clip(cv2.cvtColor(preprocessed.norm_img_t1, cv2.COLOR_RGB2GRAY) * 255.0, 0, 255).astype(np.uint8)
        h, w = g0.shape[:2]
        mask_u8 = (preprocessed.mask_t > 0).astype(np.uint8)

        # Sınır süreksizliğinden etkilenmeyen iç damar ve kontur-içi Shi-Tomasi öznitelik noktaları
        k_er = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        feature_mask = cv2.erode(mask_u8, k_er, iterations=1) * 255
        if np.count_nonzero(feature_mask) < 30:
            feature_mask = mask_u8 * 255

        pts0 = cv2.goodFeaturesToTrack(
            g0,
            maxCorners=180,
            qualityLevel=0.01,
            minDistance=4,
            blockSize=5,
            mask=feature_mask,
        )

        flow = np.zeros((h, w, 2), dtype=np.float32)
        if pts0 is not None and len(pts0) >= 8:
            lk_params = dict(
                winSize=(21, 21),
                maxLevel=4,
                criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 50, 0.003),
            )
            pts1, st_f, _ = cv2.calcOpticalFlowPyrLK(g0, g1, pts0, None, **lk_params)
            pts0_back, st_b, _ = cv2.calcOpticalFlowPyrLK(g1, g0, pts1, None, **lk_params)

            fb_err = np.linalg.norm(pts0 - pts0_back, axis=2).ravel()
            valid = (st_f.ravel() == 1) & (st_b.ravel() == 1) & (fb_err < 0.35)
            p0_good = pts0[valid].reshape(-1, 2).astype(np.float64)
            p1_good = pts1[valid].reshape(-1, 2).astype(np.float64)

            if len(p0_good) >= 6:
                disp_good = p1_good - p0_good
                # Uç aykırı vektörleri RANSAC afin modeliyle buda (inlier seçimi)
                _, inliers = cv2.estimateAffine2D(p0_good, p1_good, method=cv2.RANSAC, ransacReprojThreshold=0.75)
                if inliers is not None and np.count_nonzero(inliers) >= 6:
                    inl = inliers.ravel() == 1
                    p0_good = p0_good[inl]
                    disp_good = disp_good[inl]

                # Thin-Plate Spline (degree=1 doğrusal afin uzayı sıfır bükülme enerjisinde tam korur)
                rbf = RBFInterpolator(
                    p0_good,
                    disp_good,
                    kernel="thin_plate_spline",
                    smoothing=self.smoothing,
                    degree=1,
                )
                ys, xs = np.nonzero(mask_u8 > 0)
                query_xy = np.column_stack([xs.astype(np.float64), ys.astype(np.float64)])
                pred_disp = rbf(query_xy).astype(np.float32)
                flow[ys, xs, 0] = pred_disp[:, 0]
                flow[ys, xs, 1] = pred_disp[:, 1]
                vel = np.zeros((h, w, 3), dtype=np.float32)
                vel[..., 0] = flow[..., 0] / preprocessed.dt_hours
                vel[..., 1] = flow[..., 1] / preprocessed.dt_hours
                return M02Output(
                    plant_id=preprocessed.plant_id,
                    displacement_px=flow,
                    velocity_field=vel,
                    confidence_map=preprocessed.eroded_mask_t.astype(np.float32),
                    dt_hours=preprocessed.dt_hours,
                    method="method_a_tvl1",
                )

        # Yeterli köşe yoksa referans Farnebäck'e geri düş
        return ReferenceFarnebackM02Engine().compute_flow(preprocessed)


def build_samples(
    num_pairs: int,
    height: int,
    width: int,
    seed: int,
    real_dir: Path | None,
) -> list[SyntheticPairSample]:
    grid = build_benchmark_parameter_grid(num_pairs=num_pairs, seed=seed)
    real_pool = load_real_leaf_pool(real_dir, target_hw=(height, width), max_sources=60) if real_dir else None

    samples: list[SyntheticPairSample] = []
    for idx, params in enumerate(grid):
        if real_pool is not None:
            _, rgb, mask = real_pool[idx % len(real_pool)]
        else:
            rgb, mask = create_synthetic_rosette_base(height=height, width=width, seed=seed + (idx % 20))
        samples.append(generate_synthetic_pair(rgb, mask, params=params, sample_id=f"syn_{idx:04d}"))
    return samples


def main() -> int:
    parser = argparse.ArgumentParser(description="Hafta 2 M02 T-VER-01 & R01 Çapraz Doğrulama Koşucusu")
    parser.add_argument("--real-dir", type=Path, default=None, help="Gerçek yaprak kareleri şema klasörü.")
    parser.add_argument("--num-pairs", type=int, default=60, help="Değerlendirilecek sentetik çift sayısı (tam set: 500).")
    parser.add_argument("--height", type=int, default=256)
    parser.add_argument("--width", type=int, default=256)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--include-tvl1", action="store_true", help="Referans DualTVL1 motorunu da karşılaştırmaya ekler.")
    parser.add_argument("--include-r01-tps", action="store_true", help="R01 B-Planı (Kontur/Damar TPS) referans motorunu karşılaştırmaya ekler.")
    parser.add_argument("--include-merged-m02", action="store_true", help="PR #2 ile birleştirilen gerçek M02 motorlarını (FarnebackEngine & TVL1Engine) sınar.")
    parser.add_argument("--include-r03-dis", action="store_true", help="Hafta 6 Yöntem B / R03 B-Planı (DIS Optical Flow + varsa RAFT) motorlarını sınar.")
    parser.add_argument(
        "--out-report",
        type=Path,
        default=PROJECT_ROOT / "outputs" / "m02_week2_verification" / "m02_t_ver_01_r01_report.json",
    )
    args = parser.parse_args()

    samples = build_samples(args.num_pairs, args.height, args.width, args.seed, args.real_dir)

    engines: list[tuple[str, OpticalFlowEngineBase]] = [("baseline_farneback", ReferenceFarnebackM02Engine())]
    if args.include_tvl1 and hasattr(cv2, "optflow"):
        engines.append(("method_a_tvl1_raw", ReferenceTVL1M02Engine(lambda_tv=0.08)))
    if args.include_r01_tps:
        engines.append(("method_a_r01_contour_tps", ReferenceContourTPSEngine(smoothing=0.5)))
    if args.include_merged_m02:
        from m02.engines import FarnebackEngine, TVL1Engine

        engines.append(("m02_pr2_farneback", FarnebackEngine()))
        engines.append(("m02_pr2_tvl1", TVL1Engine()))
    if args.include_r03_dis:
        from verification.week6_method_b_r03 import OptionalRAFTM02Engine, R03DisOpticalFlowEngine

        engines.append(("method_b_r03_dis", R03DisOpticalFlowEngine()))
        ok_raft, _ = OptionalRAFTM02Engine.check_availability()
        if ok_raft:
            engines.append(("method_b_raft_small", OptionalRAFTM02Engine()))

    results = []
    for label, eng in engines:
        rep = evaluate_m02_engine_on_samples(eng, samples)
        rep.engine_name = label
        results.append(rep.to_dict())
        print(f"=== [{rep.engine_name}] ({rep.num_pairs} çift) ===")
        print(
            f"  F02 Saf Büyüme EPE     : {rep.pure_growth_mean_epe_px:.4f} px (<= 0.20 px: {rep.passed_f02_pure_epe}) | "
            f"Azalma: %{rep.pure_growth_epe_reduction_pct:.2f}"
        )
        print(f"  F02 Eğilme+Büyüme EPE  : {rep.combined_tilt_mean_epe_px:.4f} px (<= 1.25 px: {rep.passed_f02_combined_epe})")
        print(f"  F03 Bağıl Diverjans MAE: %{rep.pure_growth_mean_div_mae_pct:.2f} (<= %5.0: {rep.passed_f03_divergence_mae})")
        print(
            f"  R01 Merkez/Kenar Oranı : {rep.mean_center_to_edge_ratio:.2f}x "
            f"(Tetiklenme: %{rep.r01_trigger_rate_pct:.1f} | B-Planı Gerekli: {rep.r01_b_plan_required})"
        )

    payload = {
        "source_mode": "real_images" if args.real_dir else "procedural_rosette",
        "real_dir": str(args.real_dir) if args.real_dir else None,
        "num_pairs": args.num_pairs,
        "resolution": [args.width, args.height],
        "engines": results,
    }
    args.out_report.parent.mkdir(parents=True, exist_ok=True)
    args.out_report.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[TAMAM] Hafta 2 M02 Doğrulama Raporu kaydedildi -> {args.out_report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
