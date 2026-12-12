"""Enterprise Telecom CVM Model Training & Isotonic Calibration Pipeline.

Trains:
    1. Baseline: Cost-sensitive L2 Logistic Regression (with Median Imputation + StandardScaler).
    2. Champion: LightGBM Classifier using GOSS (Gradient-based One-Side Sampling),
       histogram binning, and algorithmic `scale_pos_weight` (rejecting SMOTE).
    3. Post-Hoc Calibration: Non-parametric Isotonic Regression fitted strictly on
       the held-out chronological validation split to prevent overfitting.

Acronyms:
    CVM: Customer Value Management
    GOSS: Gradient-based One-Side Sampling
    SMOTE: Synthetic Minority Over-sampling Technique
    OOT: Out-of-Time
"""

from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

os.environ.setdefault("LOKY_MAX_CPU_COUNT", str(os.cpu_count() or 4))

import joblib
import lightgbm as lgb
import numpy as np
import polars as pl
import yaml
from sklearn.impute import SimpleImputer
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("CVM.Train")

NON_FEATURE_COLS = {"msno", "is_churn", "proxy_tnps_score"}


def load_config(config_path: str = "configs/config.yaml") -> Dict[str, Any]:
    """Load enterprise CVM configuration."""
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def prepare_feature_matrices(
    df: pl.DataFrame,
    feature_cols: List[str] | None = None,
) -> Tuple[np.ndarray, np.ndarray, List[str]]:
    """Convert a Polars feature DataFrame into dense float64 numpy arrays."""
    if feature_cols is None:
        feature_cols = [c for c in df.columns if c not in NON_FEATURE_COLS]
    X = df.select(feature_cols).to_numpy().astype(np.float64)
    y = df["is_churn"].to_numpy().astype(np.int32)
    return X, y, feature_cols


def train_baseline_model(X_train: np.ndarray, y_train: np.ndarray, seed: int = 42) -> Pipeline:
    """Train cost-sensitive Logistic Regression baseline with strict pipeline scaling."""
    logger.info("Training Baseline: Cost-Sensitive Logistic Regression (L2)...")
    pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
        (
            "clf",
            LogisticRegression(
                class_weight="balanced",
                solver="lbfgs",
                max_iter=1000,
                random_state=seed,
            ),
        ),
    ])
    pipeline.fit(X_train, y_train)
    return pipeline


def train_champion_lightgbm(
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_val: np.ndarray,
    y_val: np.ndarray,
    config: Dict[str, Any],
) -> Tuple[lgb.LGBMClassifier, float]:
    """Train Champion LightGBM with GOSS and algorithmic class reweighting."""
    n_neg = int((y_train == 0).sum())
    n_pos = max(1, int((y_train == 1).sum()))
    scale_pos_weight = float(n_neg / n_pos)
    model_cfg = config["model"]
    seed = config["system"]["random_seed"]

    logger.info(
        "Training Champion LightGBM GOSS (n_train=%d, pos_rate=%.2f%%, scale_pos_weight=%.2f)...",
        len(y_train),
        (n_pos / len(y_train)) * 100,
        scale_pos_weight,
    )

    clf = lgb.LGBMClassifier(
        data_sample_strategy="goss",
        top_rate=0.25,
        other_rate=0.15,
        n_estimators=220,
        learning_rate=float(model_cfg["learning_rate"]),
        num_leaves=int(model_cfg["num_leaves"]),
        max_depth=7,
        colsample_bytree=0.85,
        min_child_samples=60,
        reg_alpha=0.5,
        reg_lambda=2.0,
        scale_pos_weight=scale_pos_weight,
        random_state=seed,
        n_jobs=-1,
        verbose=-1,
    )

    clf.fit(
        X_train,
        y_train,
        eval_X=X_val,
        eval_y=y_val,
        eval_metric="auc",
    )
    logger.info("LightGBM GOSS trained for %d estimators", clf.n_estimators)
    return clf, scale_pos_weight


def fit_isotonic_calibrator(
    model: lgb.LGBMClassifier,
    X_val: np.ndarray,
    y_val: np.ndarray,
) -> IsotonicRegression:
    """Fit Isotonic Regression strictly on held-out validation probabilities."""
    logger.info("Fitting Isotonic Probability Calibrator on held-out validation split (n=%d)...", len(y_val))
    raw_val_probs = model.predict_proba(X_val)[:, 1]
    calibrator = IsotonicRegression(y_min=0.001, y_max=0.999, out_of_bounds="clip")
    calibrator.fit(raw_val_probs, y_val)
    return calibrator


def run_training() -> Dict[str, Any]:
    """Execute Phase 3 training, Isotonic calibration, and artifact persistence."""
    start_time = time.perf_counter()
    config = load_config()

    processed_dir = Path(config["paths"]["processed_data_dir"])
    models_dir = Path(config["paths"]["models_dir"])
    benchmarks_dir = Path(config["paths"]["benchmarks_dir"])
    models_dir.mkdir(parents=True, exist_ok=True)
    benchmarks_dir.mkdir(parents=True, exist_ok=True)

    train_df = pl.read_parquet(processed_dir / "train_split_features.parquet")
    val_df = pl.read_parquet(processed_dir / "val_split_features.parquet")

    X_train, y_train, feature_cols = prepare_feature_matrices(train_df)
    X_val, y_val, _ = prepare_feature_matrices(val_df, feature_cols=feature_cols)

    # 1. Baseline Logistic Regression
    t0 = time.perf_counter()
    baseline_model = train_baseline_model(X_train, y_train, seed=config["system"]["random_seed"])
    baseline_train_secs = time.perf_counter() - t0

    # 2. Champion LightGBM GOSS
    t1 = time.perf_counter()
    champion_model, scale_pos_weight = train_champion_lightgbm(X_train, y_train, X_val, y_val, config)
    lgb_train_secs = time.perf_counter() - t1

    # 3. Post-hoc Isotonic Probability Calibration
    t2 = time.perf_counter()
    calibrator = fit_isotonic_calibrator(champion_model, X_val, y_val)
    calib_secs = time.perf_counter() - t2

    # 4. Persist artifacts
    joblib.dump(baseline_model, models_dir / "baseline_logreg.joblib")
    joblib.dump(champion_model, models_dir / "champion_lgbm.joblib")
    joblib.dump(calibrator, models_dir / "isotonic_calibrator.joblib")

    metadata = {
        "model_version": config["system"]["version"],
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "champion_algorithm": "LightGBM (GOSS + scale_pos_weight + Isotonic Calibration)",
        "baseline_algorithm": "LogisticRegression (L2 + class_weight=balanced)",
        "feature_names": feature_cols,
        "num_features": len(feature_cols),
        "train_rows": int(len(y_train)),
        "val_rows": int(len(y_val)),
        "train_churn_rate": round(float(y_train.mean()), 4),
        "scale_pos_weight": round(scale_pos_weight, 4),
        "best_iteration": int(champion_model.best_iteration_ or config["model"]["n_estimators"]),
        "optimal_threshold_t_star": 0.50,  # Updated by src/evaluate.py
    }

    with open(models_dir / "model_metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    total_secs = time.perf_counter() - start_time
    benchmark = {
        "pipeline_phase": "Phase 3: Model Training & Isotonic Calibration",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "total_execution_seconds": round(total_secs, 4),
        "baseline_train_seconds": round(baseline_train_secs, 4),
        "lightgbm_goss_train_seconds": round(lgb_train_secs, 4),
        "isotonic_calibration_seconds": round(calib_secs, 4),
        "scale_pos_weight": round(scale_pos_weight, 4),
    }

    with open(benchmarks_dir / "training_benchmark.json", "w", encoding="utf-8") as f:
        json.dump(benchmark, f, indent=2)

    logger.info("Phase 3 training complete in %.3fs. Models saved to %s", total_secs, models_dir)
    return benchmark


if __name__ == "__main__":
    run_training()
