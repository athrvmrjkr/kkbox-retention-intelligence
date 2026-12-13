"""Temporal Cutoff & Leakage Ablation Benchmark on Real 22.98M KKBox Data.

Quantifies how predictive signal decomposes cleanly across observation cutoffs:
    1. Pure Pre-March Cutoff (2017-02-28): Zero March billing or log signals
       (tests 30-day early-warning power from historical RFM + demographics only).
    2. Pre-Renewal Billing (2017-02-28) + March Usage Velocity (2017-03-31):
       Measures pure incremental lift from 7d-vs-30d usage decay independent of
       March billing status.
    3. Official KKBox Stage-2 Cutoff (2017-03-31): Full March RFM + Usage Velocity
       reference from `benchmarks/evaluation_metrics.json`.
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

import polars as pl
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.evaluate import optimize_cost_utility_threshold  # noqa: E402
from src.feature_engineering import build_split_features, load_config  # noqa: E402
from src.train import (  # noqa: E402
    fit_isotonic_calibrator,
    prepare_feature_matrices,
    train_champion_lightgbm,
)


def evaluate_cutoff_regime(
    name: str,
    tx_cutoff: str,
    logs_cutoff: str,
    train_targets: pl.DataFrame,
    val_targets: pl.DataFrame,
    test_targets: pl.DataFrame,
    members_lf: pl.LazyFrame,
    tx_lf: pl.LazyFrame,
    logs_lf: pl.LazyFrame,
    config: Dict[str, Any],
) -> Dict[str, Any]:
    """Build features strictly up to `tx_cutoff`/`logs_cutoff`, train LGBM GOSS, evaluate holdout."""
    t0 = time.perf_counter()
    age_min = config["data_quality"]["age_min_valid"]
    age_max = config["data_quality"]["age_max_valid"]
    cost_cfg = config["business_utility"]

    scoped_tx_lf = tx_lf.filter(pl.col("transaction_date").cast(pl.String) <= tx_cutoff)

    train_df, fit_stats = build_split_features(
        cohort_targets=train_targets,
        members_lf=members_lf,
        obs_tx_lf=scoped_tx_lf,
        user_logs_lf=logs_lf,
        cutoff_date_str=tx_cutoff,
        age_min=age_min,
        age_max=age_max,
        fit_stats=None,
        logs_cutoff_str=logs_cutoff,
    )
    val_df, _ = build_split_features(
        cohort_targets=val_targets,
        members_lf=members_lf,
        obs_tx_lf=scoped_tx_lf,
        user_logs_lf=logs_lf,
        cutoff_date_str=tx_cutoff,
        age_min=age_min,
        age_max=age_max,
        fit_stats=fit_stats,
        logs_cutoff_str=logs_cutoff,
    )
    test_df, _ = build_split_features(
        cohort_targets=test_targets,
        members_lf=members_lf,
        obs_tx_lf=scoped_tx_lf,
        user_logs_lf=logs_lf,
        cutoff_date_str=tx_cutoff,
        age_min=age_min,
        age_max=age_max,
        fit_stats=fit_stats,
        logs_cutoff_str=logs_cutoff,
    )

    X_train, y_train, feature_cols = prepare_feature_matrices(train_df)
    X_val, y_val, _ = prepare_feature_matrices(val_df, feature_cols=feature_cols)
    X_test, y_test, _ = prepare_feature_matrices(test_df, feature_cols=feature_cols)

    clf, _ = train_champion_lightgbm(X_train, y_train, X_val, y_val, config=config)
    calibrator = fit_isotonic_calibrator(clf, X_val, y_val)

    raw_probs = clf.predict_proba(X_test)[:, 1]
    cal_probs = calibrator.predict(raw_probs)

    cost_res = optimize_cost_utility_threshold(
        y_true=y_test,
        y_prob=cal_probs,
        clv=float(cost_cfg["estimated_clv"]),
        retention_rate=float(cost_cfg["retention_success_rate"]),
        offer_cost=float(cost_cfg["retention_offer_cost"]),
    )

    elapsed = time.perf_counter() - t0
    return {
        "regime": name,
        "transaction_cutoff": tx_cutoff,
        "logs_cutoff": logs_cutoff,
        "holdout_rows": int(len(y_test)),
        "holdout_churn_rate": round(float(y_test.mean()), 4),
        "calibrated_pr_auc": round(float(average_precision_score(y_test, cal_probs)), 4),
        "calibrated_roc_auc": round(float(roc_auc_score(y_test, cal_probs)), 4),
        "raw_brier_score": round(float(brier_score_loss(y_test, raw_probs)), 4),
        "calibrated_brier_score": round(float(brier_score_loss(y_test, cal_probs)), 4),
        "optimal_threshold_t_star": cost_res["optimal_threshold_t_star"],
        "profit_lift_vs_default_0_50": cost_res["profit_lift_vs_default_0_50"],
        "elapsed_seconds": round(elapsed, 2),
    }


def main() -> None:
    """Execute strict temporal cutoff ablation on the real 970,960 KKBox cohort."""
    config = load_config()
    raw_dir = Path(config["paths"]["raw_data_dir"])
    processed_dir = Path(config["paths"]["processed_data_dir"])
    benchmarks_dir = Path(config["paths"]["benchmarks_dir"])

    train_targets = pl.read_parquet(processed_dir / "train_split_targets.parquet")
    val_targets = pl.read_parquet(processed_dir / "val_split_targets.parquet")
    test_targets = pl.read_parquet(processed_dir / "test_cohort_targets.parquet")

    members_lf = pl.scan_parquet(raw_dir / "members.parquet")
    tx_lf = pl.scan_parquet(raw_dir / "transactions.parquet")
    logs_lf = pl.scan_parquet(raw_dir / "user_logs.parquet")

    pure_feb = evaluate_cutoff_regime(
        name="1_early_warning_pre_march_rfm_only",
        tx_cutoff="20170228",
        logs_cutoff="20170228",
        train_targets=train_targets,
        val_targets=val_targets,
        test_targets=test_targets,
        members_lf=members_lf,
        tx_lf=tx_lf,
        logs_lf=logs_lf,
        config=config,
    )

    feb_tx_march_logs = evaluate_cutoff_regime(
        name="2_pre_renewal_billing_plus_march_velocity",
        tx_cutoff="20170228",
        logs_cutoff="20170331",
        train_targets=train_targets,
        val_targets=val_targets,
        test_targets=test_targets,
        members_lf=members_lf,
        tx_lf=tx_lf,
        logs_lf=logs_lf,
        config=config,
    )

    with open(benchmarks_dir / "evaluation_metrics.json", "r", encoding="utf-8") as f:
        official = json.load(f)

    official_summary = {
        "regime": "3_official_kkbox_stage2_cutoff_20170331",
        "transaction_cutoff": "20170331",
        "logs_cutoff": "20170331",
        "holdout_rows": official["oot_test_rows"],
        "holdout_churn_rate": official["oot_churn_prevalence"],
        "calibrated_pr_auc": official["calibrated_lightgbm_goss"]["pr_auc"],
        "calibrated_roc_auc": official["calibrated_lightgbm_goss"]["roc_auc"],
        "raw_brier_score": official["raw_lightgbm_goss"]["brier_score"],
        "calibrated_brier_score": official["calibrated_lightgbm_goss"]["brier_score"],
        "optimal_threshold_t_star": official["cost_utility_optimization"]["optimal_threshold_t_star"],
        "profit_lift_vs_default_0_50": official["cost_utility_optimization"]["profit_lift_vs_default_0_50"],
    }

    report = {
        "benchmark_name": "Temporal Leakage & Observation Cutoff Ablation (970,960 KKBox Cohort)",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "regimes": [pure_feb, feb_tx_march_logs, official_summary],
    }

    with open(benchmarks_dir / "temporal_ablation_benchmark.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
