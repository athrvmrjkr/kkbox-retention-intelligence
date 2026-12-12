"""Enterprise Telecom CVM Domain Feature Engineering Pipeline.

Uses Polars lazy scanning (`scan_parquet`) with column projection and streaming
execution to build demographic, RFM billing friction, 7d-vs-30d Usage Velocity,
and Proxy tNPS (Transactional Net Promoter Score) features without future leakage.

Strict Featurization Ordering (`ml-best-practices`):
    Imputation medians and city frequency maps are fitted ONLY on the training
    split, then applied unchanged to calibration-validation and OOT test splits.

Acronyms:
    CVM: Customer Value Management
    RFM: Recency, Frequency, Monetary
    tNPS: Transactional Net Promoter Score
    OOT: Out-of-Time
    ARPU: Average Revenue Per User
"""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import polars as pl
import yaml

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
    members_df: pl.DataFrame | pl.LazyFrame,
    cutoff_date_str: str = "20170228",
    age_min: int = 14,
    age_max: int = 85,
    fitted_median_age: Optional[float] = None,
    fitted_city_freq: Optional[Dict[int, float]] = None,
) -> Tuple[pl.DataFrame, Dict[str, Any]]:
    """Engineer sanitized demographic, tenure, and frequency-encoded city features."""
    logger.info("Extracting demographic & tenure features (cutoff=%s)...", cutoff_date_str)
    cutoff_dt = datetime.strptime(cutoff_date_str, "%Y%m%d")

    lf = members_df.lazy() if isinstance(members_df, pl.DataFrame) else members_df
    members_cols = lf.select(
        ["msno", "city", "bd", "gender", "registered_via", "registration_init_time"]
    ).collect(engine="streaming")

    # Fit statistics ONLY when not provided (i.e., on training split)
    if fitted_median_age is None:
        valid_ages = members_cols.filter(
            (pl.col("bd") >= age_min) & (pl.col("bd") <= age_max)
        )["bd"]
        median_age = float(valid_ages.median()) if len(valid_ages) > 0 else 30.0
    else:
        median_age = fitted_median_age

    if fitted_city_freq is None:
        total_n = max(1, members_cols.height)
        city_counts = members_cols.group_by("city").agg((pl.len() / total_n).alias("city_freq"))
        city_freq_map = {int(r["city"]): float(r["city_freq"]) for r in city_counts.to_dicts() if r["city"] is not None}
    else:
        city_freq_map = fitted_city_freq

    demo_df = members_cols.with_columns([
        pl.when((pl.col("bd").is_null()) | (pl.col("bd") < age_min) | (pl.col("bd") > age_max))
        .then(1)
        .otherwise(0)
        .alias("is_age_outlier"),
        pl.when((pl.col("bd").is_null()) | (pl.col("bd") < age_min) | (pl.col("bd") > age_max))
        .then(median_age)
        .otherwise(pl.col("bd"))
        .cast(pl.Float64)
        .alias("age_imputed"),
        pl.when(pl.col("gender") == "male")
        .then(1)
        .when(pl.col("gender") == "female")
        .then(2)
        .otherwise(0)
        .cast(pl.Int32)
        .alias("gender_encoded"),
        pl.col("city")
        .replace_strict(city_freq_map, default=0.01)
        .cast(pl.Float64)
        .alias("city_freq"),
        (pl.lit(cutoff_dt) - pl.col("registration_init_time").cast(pl.String).str.strptime(pl.Date, "%Y%m%d", strict=False))
        .dt.total_days()
        .fill_null(365)
        .cast(pl.Int64)
        .alias("tenure_days"),
    ])

    result = demo_df.select([
        "msno",
        "city",
        "city_freq",
        "registered_via",
        "gender_encoded",
        "age_imputed",
        "is_age_outlier",
        "tenure_days",
    ])
    median_tenure = float(result["tenure_days"].median() or 365.0)
    return result, {"median_age": median_age, "city_freq_map": city_freq_map, "median_tenure": median_tenure}


def extract_transaction_rfm_features(
    obs_tx_df: pl.DataFrame | pl.LazyFrame,
    cutoff_date_str: str = "20170228",
) -> pl.DataFrame:
    """Extract RFM (Recency, Frequency, Monetary) and billing friction features via streaming."""
    logger.info("Extracting RFM & billing friction features (cutoff=%s)...", cutoff_date_str)
    cutoff_dt = datetime.strptime(cutoff_date_str, "%Y%m%d")

    lf = obs_tx_df.lazy() if isinstance(obs_tx_df, pl.DataFrame) else obs_tx_df

    tx_enriched = (
        lf.select([
            "msno",
            "payment_plan_days",
            "plan_list_price",
            "actual_amount_paid",
            "is_auto_renew",
            "transaction_date",
            "membership_expire_date",
            "is_cancel",
        ])
        .with_columns([
            pl.col("transaction_date").cast(pl.String),
            pl.col("membership_expire_date").cast(pl.String),
        ])
        .filter(pl.col("transaction_date") <= cutoff_date_str)
        .sort(["msno", "transaction_date"])
        .with_columns([
            ((pl.col("plan_list_price") - pl.col("actual_amount_paid")) / (pl.col("plan_list_price") + 1e-5))
            .alias("discount_ratio"),
            pl.col("transaction_date").str.strptime(pl.Date, "%Y%m%d", strict=False).alias("tx_date_parsed"),
            pl.col("membership_expire_date").str.strptime(pl.Date, "%Y%m%d", strict=False).alias("exp_date_parsed"),
            (pl.col("payment_plan_days") <= 30).cast(pl.Int32).alias("is_short_term_plan"),
            # Auto-renew 1 -> 0 drop detector per subscriber
            (
                (pl.col("is_auto_renew").shift(1).over("msno") == 1)
                & (pl.col("is_auto_renew") == 0)
            )
            .cast(pl.Int32)
            .fill_null(0)
            .alias("auto_renew_drop_event"),
        ])
    )

    rfm_agg = (
        tx_enriched.group_by("msno")
        .agg([
            pl.len().alias("tx_frequency"),
            pl.col("actual_amount_paid").sum().cast(pl.Float64).alias("tx_monetary_total"),
            pl.col("actual_amount_paid").mean().cast(pl.Float64).alias("tx_arpu_mean"),
            pl.col("discount_ratio").mean().cast(pl.Float64).alias("tx_discount_elasticity_mean"),
            pl.col("is_auto_renew").mean().cast(pl.Float64).alias("auto_renew_ratio"),
            pl.col("is_auto_renew").last().cast(pl.Int32).alias("latest_is_auto_renew"),
            pl.col("auto_renew_drop_event").sum().cast(pl.Int32).alias("auto_renew_volatility"),
            pl.col("is_cancel").max().cast(pl.Int32).alias("has_previously_cancelled"),
            pl.col("is_short_term_plan").last().cast(pl.Int32).alias("latest_plan_is_short_term"),
            pl.col("tx_date_parsed").max().alias("latest_tx_date"),
            pl.col("exp_date_parsed").max().alias("latest_exp_date"),
        ])
        .with_columns([
            (pl.lit(cutoff_dt) - pl.col("latest_tx_date")).dt.total_days().fill_null(30).alias("days_since_last_tx"),
            (pl.col("latest_exp_date") - pl.lit(cutoff_dt)).dt.total_days().fill_null(0).alias("days_until_expiration"),
        ])
        .drop(["latest_tx_date", "latest_exp_date"])
    )

    return rfm_agg.collect(engine="streaming")


def extract_usage_velocity_features(
    user_logs_df: pl.DataFrame | pl.LazyFrame,
    cutoff_date_str: str = "20170228",
) -> pl.DataFrame:
    """Extract 7-day vs. 30-day Usage Velocity and engagement ratios via streaming projection."""
    logger.info("Extracting 7d-vs-30d Usage Velocity (cutoff=%s)...", cutoff_date_str)
    cutoff_dt = datetime.strptime(cutoff_date_str, "%Y%m%d")
    cutoff_30d_dt = cutoff_dt - timedelta(days=30)
    cutoff_7d_dt = cutoff_dt - timedelta(days=7)

    lf = user_logs_df.lazy() if isinstance(user_logs_df, pl.DataFrame) else user_logs_df

    logs_window = (
        lf.select(["msno", "date", "total_secs", "num_100", "num_unq"])
        .with_columns(pl.col("date").cast(pl.String).str.strptime(pl.Date, "%Y%m%d", strict=False).alias("log_date_parsed"))
        .filter((pl.col("log_date_parsed") <= cutoff_dt) & (pl.col("log_date_parsed") > cutoff_30d_dt))
    )

    agg_30d = logs_window.group_by("msno").agg([
        pl.col("total_secs").mean().alias("mean_daily_secs_30d"),
        pl.col("total_secs").sum().alias("total_secs_30d"),
        pl.col("num_100").sum().alias("total_num_100_30d"),
        pl.col("num_unq").sum().alias("total_num_unq_30d"),
        pl.len().alias("active_days_30d"),
    ])

    agg_7d = (
        logs_window.filter(pl.col("log_date_parsed") > cutoff_7d_dt)
        .group_by("msno")
        .agg([
            pl.col("total_secs").mean().alias("mean_daily_secs_7d"),
            pl.len().alias("active_days_7d"),
        ])
    )

    velocity_lf = (
        agg_30d.join(agg_7d, on="msno", how="left")
        .with_columns([
            pl.col("mean_daily_secs_7d").fill_null(0.0),
            pl.col("active_days_7d").fill_null(0),
            (30 - pl.col("active_days_30d")).clip(0, 30).alias("inactivity_days_30d"),
        ])
        .with_columns([
            ((pl.col("mean_daily_secs_7d") + 1e-4) / (pl.col("mean_daily_secs_30d") + 1e-4)).alias("usage_velocity_7_30"),
            (pl.col("total_num_100_30d") / (pl.col("total_secs_30d") / 180.0 + 1e-4)).alias("completion_ratio_30d"),
            (pl.col("total_num_unq_30d") / (pl.col("total_secs_30d") / 180.0 + 1e-4)).alias("diversity_ratio_30d"),
        ])
        .select([
            "msno",
            "mean_daily_secs_30d",
            "mean_daily_secs_7d",
            "usage_velocity_7_30",
            "active_days_30d",
            "inactivity_days_30d",
            "completion_ratio_30d",
            "diversity_ratio_30d",
        ])
    )

    return velocity_lf.collect(engine="streaming")


def add_proxy_tnps_feature(df: pl.DataFrame) -> pl.DataFrame:
    """Compute Inferred Transactional Net Promoter Score (Proxy tNPS, 0-10 scale).

    Derived from behavioral friction indicators (auto-renew failure, usage collapse,
    cancellation history) and loyalty signals (tenure, completion depth).
    """
    return df.with_columns(
        (
            8.0
            - pl.when(pl.col("latest_is_auto_renew") == 0).then(2.5).otherwise(0.0)
            - pl.when((pl.col("active_days_30d") > 0) & (pl.col("usage_velocity_7_30") < 0.35)).then(3.0).otherwise(0.0)
            - pl.when(pl.col("has_previously_cancelled") == 1).then(3.5).otherwise(0.0)
            + pl.when(pl.col("tenure_days") > 730).then(1.0).otherwise(0.0)
            + pl.when(pl.col("completion_ratio_30d") > 0.75).then(1.0).otherwise(0.0)
        )
        .clip(0.0, 10.0)
        .alias("proxy_tnps_score")
    )


def build_split_features(
    cohort_targets: pl.DataFrame,
    members_lf: pl.LazyFrame,
    obs_tx_lf: pl.LazyFrame,
    user_logs_lf: pl.LazyFrame,
    cutoff_date_str: str,
    age_min: int,
    age_max: int,
    fit_stats: Optional[Dict[str, Any]] = None,
    logs_cutoff_str: Optional[str] = None,
) -> Tuple[pl.DataFrame, Dict[str, Any]]:
    """Build leakage-free feature matrix for a single temporal cohort split."""
    targets_lf = cohort_targets.lazy().select("msno")
    # Semi-join down to split subscribers BEFORE heavy aggregations to cap RAM usage
    cohort_members = members_lf.join(targets_lf, on="msno", how="semi")
    cohort_tx = obs_tx_lf.join(targets_lf, on="msno", how="semi")
    cohort_logs = user_logs_lf.join(targets_lf, on="msno", how="semi")

    demo_features, stats = extract_demographic_features(
        members_df=cohort_members,
        cutoff_date_str=cutoff_date_str,
        age_min=age_min,
        age_max=age_max,
        fitted_median_age=fit_stats["median_age"] if fit_stats else None,
        fitted_city_freq=fit_stats["city_freq_map"] if fit_stats else None,
    )
    rfm_features = extract_transaction_rfm_features(obs_tx_df=cohort_tx, cutoff_date_str=cutoff_date_str)
    velocity_features = extract_usage_velocity_features(
        user_logs_df=cohort_logs,
        cutoff_date_str=logs_cutoff_str or cutoff_date_str,
    )

    master_df = (
        cohort_targets.join(demo_features, on="msno", how="left")
        .join(rfm_features, on="msno", how="left")
        .join(velocity_features, on="msno", how="left")
        .with_columns([
            # Demographics fallback for subscribers missing from members table
            pl.col("city").fill_null(-1),
            pl.col("city_freq").fill_null(0.01),
            pl.col("registered_via").fill_null(-1),
            pl.col("gender_encoded").fill_null(0),
            pl.col("age_imputed").fill_null(stats["median_age"]),
            pl.col("is_age_outlier").fill_null(1),
            pl.col("tenure_days").fill_null(int(stats["median_tenure"])),
            # RFM fallback
            pl.col("tx_frequency").fill_null(0),
            pl.col("tx_monetary_total").fill_null(0.0),
            pl.col("tx_arpu_mean").fill_null(0.0),
            pl.col("tx_discount_elasticity_mean").fill_null(0.0),
            pl.col("auto_renew_ratio").fill_null(0.0),
            pl.col("latest_is_auto_renew").fill_null(0),
            pl.col("auto_renew_volatility").fill_null(0),
            pl.col("has_previously_cancelled").fill_null(0),
            pl.col("latest_plan_is_short_term").fill_null(1),
            pl.col("days_since_last_tx").fill_null(60),
            pl.col("days_until_expiration").fill_null(0),
            # Telemetry fallback for dormant users
            pl.col("mean_daily_secs_30d").fill_null(0.0),
            pl.col("mean_daily_secs_7d").fill_null(0.0),
            pl.col("usage_velocity_7_30").fill_null(1.0),
            pl.col("active_days_30d").fill_null(0),
            pl.col("inactivity_days_30d").fill_null(30),
            pl.col("completion_ratio_30d").fill_null(0.0),
            pl.col("diversity_ratio_30d").fill_null(0.0),
        ])
    )
    master_df = add_proxy_tnps_feature(master_df)
    return master_df, stats


def build_feature_matrix() -> Dict[str, Any]:
    """Execute Phase 2: Build train, calibration-val, and OOT test Parquet feature stores."""
    start_time = time.perf_counter()
    config = load_config()

    raw_dir = Path(config["paths"]["raw_data_dir"])
    processed_dir = Path(config["paths"]["processed_data_dir"])
    benchmarks_dir = Path(config["paths"]["benchmarks_dir"])

    train_cutoff = config["temporal_validation"]["train_cutoff_date"].replace("-", "")
    test_cutoff = config["temporal_validation"]["test_cutoff_date"].replace("-", "")
    logs_cutoff = train_cutoff

    pipeline_meta_file = benchmarks_dir / "data_pipeline_benchmark.json"
    if pipeline_meta_file.exists():
        with open(pipeline_meta_file, "r", encoding="utf-8") as f:
            p_meta = json.load(f)
        train_cutoff = p_meta.get("train_cutoff_applied", train_cutoff)
        test_cutoff = p_meta.get("oot_test_cutoff_applied", test_cutoff)
        logs_cutoff = p_meta.get("logs_cutoff_applied", train_cutoff)

    age_min = config["data_quality"]["age_min_valid"]
    age_max = config["data_quality"]["age_max_valid"]

    # Lazy Parquet scans (projection + predicate pushdown)
    members_lf = pl.scan_parquet(raw_dir / "members.parquet")
    user_logs_lf = pl.scan_parquet(raw_dir / "user_logs.parquet")
    train_obs_tx_lf = pl.scan_parquet(processed_dir / "train_observation_tx.parquet")
    test_obs_tx_lf = pl.scan_parquet(processed_dir / "test_observation_tx.parquet")

    train_split_targets = pl.read_parquet(processed_dir / "train_split_targets.parquet")
    val_split_targets = pl.read_parquet(processed_dir / "val_split_targets.parquet")
    oot_test_targets = pl.read_parquet(processed_dir / "test_cohort_targets.parquet")

    # 1. Fit feature transformers STRICTLY on train split
    t_feat_start = time.perf_counter()
    train_df, fit_stats = build_split_features(
        cohort_targets=train_split_targets,
        members_lf=members_lf,
        obs_tx_lf=train_obs_tx_lf,
        user_logs_lf=user_logs_lf,
        cutoff_date_str=train_cutoff,
        age_min=age_min,
        age_max=age_max,
        fit_stats=None,
        logs_cutoff_str=logs_cutoff,
    )
    # 2. Apply learned train statistics to validation and OOT test splits
    val_df, _ = build_split_features(
        cohort_targets=val_split_targets,
        members_lf=members_lf,
        obs_tx_lf=train_obs_tx_lf,
        user_logs_lf=user_logs_lf,
        cutoff_date_str=train_cutoff,
        age_min=age_min,
        age_max=age_max,
        fit_stats=fit_stats,
        logs_cutoff_str=logs_cutoff,
    )
    oot_test_df, _ = build_split_features(
        cohort_targets=oot_test_targets,
        members_lf=members_lf,
        obs_tx_lf=test_obs_tx_lf,
        user_logs_lf=user_logs_lf,
        cutoff_date_str=test_cutoff,
        age_min=age_min,
        age_max=age_max,
        fit_stats=fit_stats,
        logs_cutoff_str=logs_cutoff,
    )

    # Full 50K cohort feature matrix for batch scoring / backward compatibility
    full_cohort_df = pl.concat([train_df, val_df])
    feat_compute_secs = time.perf_counter() - t_feat_start

    train_df.write_parquet(processed_dir / "train_split_features.parquet", compression="snappy")
    val_df.write_parquet(processed_dir / "val_split_features.parquet", compression="snappy")
    oot_test_df.write_parquet(processed_dir / "test_features.parquet", compression="snappy")
    full_cohort_df.write_parquet(processed_dir / "train_features.parquet", compression="snappy")

    elapsed_time = time.perf_counter() - start_time
    logger.info(
        "Phase 2 complete in %.4fs (50K cohort feature compute=%.4fs, cols=%d).",
        elapsed_time,
        feat_compute_secs,
        full_cohort_df.width,
    )

    feature_names = [c for c in full_cohort_df.columns if c not in ["msno", "is_churn"]]
    benchmark_metrics = {
        "pipeline_phase": "Phase 2: Streaming Domain Feature Engineering",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "execution_time_seconds": round(elapsed_time, 4),
        "feature_compute_seconds_50k": round(feat_compute_secs, 4),
        "total_rows": full_cohort_df.height,
        "train_split_rows": train_df.height,
        "val_split_rows": val_df.height,
        "oot_test_rows": oot_test_df.height,
        "total_features": len(feature_names),
        "feature_names": feature_names,
        "fitted_train_median_age": fit_stats["median_age"],
        "target_distribution": {
            "retained_0": int(full_cohort_df.filter(pl.col("is_churn") == 0).height),
            "churned_1": int(full_cohort_df.filter(pl.col("is_churn") == 1).height),
        },
        "compression": "snappy",
        "file_format": "apache_parquet",
    }

    with open(benchmarks_dir / "feature_engineering_benchmark.json", "w", encoding="utf-8") as f:
        json.dump(benchmark_metrics, f, indent=2)

    return benchmark_metrics


if __name__ == "__main__":
    build_feature_matrix()
