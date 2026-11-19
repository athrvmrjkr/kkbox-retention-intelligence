"""Enterprise Telecom CVM Domain Feature Engineering Pipeline.

Transforms raw demographic, transactional, and telemetry logs into an ML-ready
feature store with zero temporal leakage.

Acronyms:
    CVM: Customer Value Management
    RFM: Recency, Frequency, Monetary
    GBDT: Gradient Boosted Decision Tree
    ARPU: Average Revenue Per User
    RAM: Random Access Memory
"""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict

import numpy as np
import polars as pl
import yaml

# Structured logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("CVM.FeatureEngineering")


def load_config(config_path: str = "configs/config.yaml") -> Dict[str, Any]:
    """Load enterprise CVM configuration."""
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def extract_demographic_features(
    members_df: pl.DataFrame,
    cutoff_date_str: str = "20170228",
    age_min: int = 14,
    age_max: int = 85,
) -> pl.DataFrame:
    """Engineer sanitized demographic and customer tenure features.

    Handles realistic billing anomalies:
    - Ages outside [age_min, age_max] are treated as outliers and imputed with the median.
    - Creates a binary indicator: is_age_outlier.
    - Computes subscriber tenure in days relative to the strict cutoff date.

    Args:
        members_df: Polars DataFrame of customer demographic records.
        cutoff_date_str: Observation boundary in YYYYMMDD string format.
        age_min: Minimum physiologically plausible age.
        age_max: Maximum physiologically plausible age.

    Returns:
        Polars DataFrame with cleaned demographic features.
    """
    logger.info("Extracting demographic & tenure features...")
    cutoff_dt = datetime.strptime(cutoff_date_str, "%Y%m%d")

    # 1. Identify age outliers
    valid_ages = members_df.filter(
        (pl.col("bd") >= age_min) & (pl.col("bd") <= age_max)
    )["bd"]

    median_age = float(valid_ages.median()) if len(valid_ages) > 0 else 30.0
    logger.info("Computed valid cohort median age: %.1f years", median_age)

    # 2. Impute and generate indicator
    demo_df = members_df.with_columns([
        pl.when((pl.col("bd") < age_min) | (pl.col("bd") > age_max))
        .then(1)
        .otherwise(0)
        .alias("is_age_outlier"),
        pl.when((pl.col("bd") < age_min) | (pl.col("bd") > age_max))
        .then(median_age)
        .otherwise(pl.col("bd"))
        .alias("age_imputed"),
        pl.col("gender").fill_null("missing").alias("gender_clean"),
    ])

    # 3. Calculate subscriber tenure in days (Cutoff - Registration Date)
    demo_df = demo_df.with_columns(
        (pl.lit(cutoff_dt) - pl.col("registration_init_time").str.strptime(pl.Date, "%Y%m%d"))
        .dt.total_days()
        .alias("tenure_days")
    )

    return demo_df.select([
        "msno",
        "city",
        "registered_via",
        "gender_clean",
        "age_imputed",
        "is_age_outlier",
        "tenure_days",
    ])


def extract_transaction_rfm_features(
    obs_tx_df: pl.DataFrame,
    cutoff_date_str: str = "20170228",
) -> pl.DataFrame:
    """Extract RFM (Recency, Frequency, Monetary) and billing friction features.

    Features engineered:
    - Recency: Days since most recent transaction prior to cutoff.
    - Frequency: Count of historical recharge/payment events.
    - Monetary: Total and average revenue paid (ARPU proxy).
    - Auto-renew volatility: Ratio of auto-renew payments and latest auto-renew toggle.
    - Discount elasticity: Discrepancy between list price and actual amount paid.
    - Contract lock-in: Days remaining until expiration relative to cutoff.

    Args:
        obs_tx_df: Strictly historical transactions (<= cutoff_date).
        cutoff_date_str: Observation boundary in YYYYMMDD string format.

    Returns:
        Polars DataFrame of aggregated RFM features per subscriber.
    """
    logger.info("Extracting RFM & billing friction features from %d transactions...", obs_tx_df.height)
    cutoff_dt = datetime.strptime(cutoff_date_str, "%Y%m%d")

    # Add transaction-level discount elasticity
    tx_enriched = obs_tx_df.with_columns([
        ((pl.col("plan_list_price") - pl.col("actual_amount_paid")) / (pl.col("plan_list_price") + 1e-5))
        .alias("discount_ratio"),
        pl.col("transaction_date").str.strptime(pl.Date, "%Y%m%d").alias("tx_date_parsed"),
        pl.col("membership_expire_date").str.strptime(pl.Date, "%Y%m%d").alias("exp_date_parsed"),
        (pl.col("payment_plan_days") <= 30).cast(pl.Int32).alias("is_short_term_plan"),
    ])

    # Aggregations grouped by subscriber (msno)
    rfm_agg = tx_enriched.group_by("msno").agg([
        # Frequency
        pl.len().alias("tx_frequency"),
        # Monetary
        pl.col("actual_amount_paid").sum().alias("tx_monetary_total"),
        pl.col("actual_amount_paid").mean().alias("tx_arpu_mean"),
        # Discount elasticity
        pl.col("discount_ratio").mean().alias("tx_discount_elasticity_mean"),
        # Auto-renew friction
        pl.col("is_auto_renew").mean().alias("auto_renew_ratio"),
        pl.col("is_auto_renew").last().alias("latest_is_auto_renew"),
        # Cancellation history
        pl.col("is_cancel").max().alias("has_previously_cancelled"),
        pl.col("is_short_term_plan").last().alias("latest_plan_is_short_term"),
        # Recency & Expiration
        pl.col("tx_date_parsed").max().alias("latest_tx_date"),
        pl.col("exp_date_parsed").max().alias("latest_exp_date"),
    ])

    # Compute date differentials in days
    rfm_df = rfm_agg.with_columns([
        (pl.lit(cutoff_dt) - pl.col("latest_tx_date")).dt.total_days().alias("days_since_last_tx"),
        (pl.col("latest_exp_date") - pl.lit(cutoff_dt)).dt.total_days().alias("days_until_expiration"),
    ]).drop(["latest_tx_date", "latest_exp_date"])

    return rfm_df


def extract_usage_velocity_features(
    user_logs_df: pl.DataFrame,
    cutoff_date_str: str = "20170228",
) -> pl.DataFrame:
    """Extract usage velocity and engagement telemetry ratios.

    The Crown Jewel of CVM:
    Computes the 7-day vs. 30-day velocity ratio:
        Usage Velocity = (Mean Daily Seconds in Last 7 Days) / (Mean Daily Seconds in Last 30 Days)

    Values << 1.0 indicate severe behavioral disengagement (earliest predictor of churn).

    Args:
        user_logs_df: Polars DataFrame of daily usage telemetry.
        cutoff_date_str: Observation boundary in YYYYMMDD string format.

    Returns:
        Polars DataFrame of usage velocity features per subscriber.
    """
    logger.info("Extracting 7-day vs 30-day Usage Velocity from %d daily logs...", user_logs_df.height)
    cutoff_dt = datetime.strptime(cutoff_date_str, "%Y%m%d")
    cutoff_7d_dt = cutoff_dt - timedelta(days=7)

    logs_parsed = user_logs_df.with_columns(
        pl.col("date").str.strptime(pl.Date, "%Y%m%d").alias("log_date_parsed")
    )

    # 1. 30-day aggregations (baseline)
    logs_30d = logs_parsed.filter(pl.col("log_date_parsed") <= cutoff_dt)
    agg_30d = logs_30d.group_by("msno").agg([
        pl.col("total_secs").mean().alias("mean_daily_secs_30d"),
        pl.col("total_secs").sum().alias("total_secs_30d"),
        pl.col("num_100").sum().alias("total_num_100_30d"),
        pl.col("num_unq").sum().alias("total_num_unq_30d"),
        pl.len().alias("active_days_30d"),
    ])

    # 2. 7-day aggregations (recent velocity window)
    logs_7d = logs_parsed.filter(
        (pl.col("log_date_parsed") <= cutoff_dt) & (pl.col("log_date_parsed") > cutoff_7d_dt)
    )
    agg_7d = logs_7d.group_by("msno").agg([
        pl.col("total_secs").mean().alias("mean_daily_secs_7d"),
        pl.len().alias("active_days_7d"),
    ])

    # 3. Join and calculate Velocity Ratios
    velocity_df = agg_30d.join(agg_7d, on="msno", how="left").with_columns([
        pl.col("mean_daily_secs_7d").fill_null(0.0),
        pl.col("active_days_7d").fill_null(0),
        (30 - pl.col("active_days_30d")).alias("inactivity_days_30d"),
    ])

    # Usage Velocity Ratio
    velocity_df = velocity_df.with_columns([
        ((pl.col("mean_daily_secs_7d") + 1e-4) / (pl.col("mean_daily_secs_30d") + 1e-4))
        .alias("usage_velocity_7_30"),
        (pl.col("total_num_100_30d") / (pl.col("total_secs_30d") / 180.0 + 1e-4))
        .alias("completion_ratio_30d"),
        (pl.col("total_num_unq_30d") / (pl.col("total_secs_30d") / 180.0 + 1e-4))
        .alias("diversity_ratio_30d"),
    ])

    return velocity_df.select([
        "msno",
        "mean_daily_secs_30d",
        "mean_daily_secs_7d",
        "usage_velocity_7_30",
        "active_days_30d",
        "inactivity_days_30d",
        "completion_ratio_30d",
        "diversity_ratio_30d",
    ])


def build_feature_matrix() -> Dict[str, Any]:
    """Execute Phase 2: Load tables, engineer all features, and save ML-ready matrix."""
    start_time = time.perf_counter()
    config = load_config()

    raw_dir = Path(config["paths"]["raw_data_dir"])
    processed_dir = Path(config["paths"]["processed_data_dir"])
    benchmarks_dir = Path(config["paths"]["benchmarks_dir"])
    cutoff = config["temporal_validation"]["train_cutoff_date"].replace("-", "")

    # 1. Load Parquet tables
    logger.info("Loading preprocessed Parquet tables...")
    members = pl.read_parquet(raw_dir / "members.parquet")
    obs_tx = pl.read_parquet(processed_dir / "train_observation_tx.parquet")
    user_logs = pl.read_parquet(raw_dir / "user_logs.parquet")
    cohort_targets = pl.read_parquet(processed_dir / "train_cohort_targets.parquet")

    # 2. Extract feature sets
    demo_features = extract_demographic_features(
        members_df=members,
        cutoff_date_str=cutoff,
        age_min=config["data_quality"]["age_min_valid"],
        age_max=config["data_quality"]["age_max_valid"],
    )

    rfm_features = extract_transaction_rfm_features(
        obs_tx_df=obs_tx,
        cutoff_date_str=cutoff,
    )

    velocity_features = extract_usage_velocity_features(
        user_logs_df=user_logs,
        cutoff_date_str=cutoff,
    )

    # 3. Master join on cohort targets
    logger.info("Performing master join on %d cohort subscribers...", cohort_targets.height)
    master_df = cohort_targets.join(demo_features, on="msno", how="left")
    master_df = master_df.join(rfm_features, on="msno", how="left")
    master_df = master_df.join(velocity_features, on="msno", how="left")

    # Fill default values for users without usage telemetry (dormant subscribers)
    master_df = master_df.with_columns([
        pl.col("mean_daily_secs_30d").fill_null(0.0),
        pl.col("mean_daily_secs_7d").fill_null(0.0),
        pl.col("usage_velocity_7_30").fill_null(0.0),
        pl.col("active_days_30d").fill_null(0),
        pl.col("inactivity_days_30d").fill_null(30),
        pl.col("completion_ratio_30d").fill_null(0.0),
        pl.col("diversity_ratio_30d").fill_null(0.0),
    ])

    # 4. Save to processed Parquet feature store
    output_path = processed_dir / "train_features.parquet"
    logger.info("Saving ML-ready feature matrix (%d rows, %d cols) to %s...", master_df.height, master_df.width, output_path)
    master_df.write_parquet(output_path, compression="snappy")

    elapsed_time = time.perf_counter() - start_time
    logger.info("Phase 2 Feature Engineering finished in %.3f seconds.", elapsed_time)

    # 5. Log benchmark metrics
    benchmark_metrics = {
        "pipeline_phase": "Phase 2: Domain Feature Engineering",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "execution_time_seconds": round(elapsed_time, 4),
        "total_rows": master_df.height,
        "total_features": master_df.width - 2,  # Exclude msno and is_churn
        "feature_names": [c for c in master_df.columns if c not in ["msno", "is_churn"]],
        "target_distribution": {
            "retained_0": int(master_df.filter(pl.col("is_churn") == 0).height),
            "churned_1": int(master_df.filter(pl.col("is_churn") == 1).height),
        },
        "compression": "snappy",
        "file_format": "apache_parquet",
    }

    benchmark_file = benchmarks_dir / "feature_engineering_benchmark.json"
    with open(benchmark_file, "w", encoding="utf-8") as f:
        json.dump(benchmark_metrics, f, indent=2)

    return benchmark_metrics


if __name__ == "__main__":
    build_feature_matrix()
