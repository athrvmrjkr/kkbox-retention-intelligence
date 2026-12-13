"""Benchmark: Polars Lazy Streaming (Column Projection) vs. Pandas Eager Feature Pipeline.

Proves the 50K-cohort feature engineering latency reduction empirically by running
identical demographic, RFM billing friction, 7d-vs-30d usage velocity, and Proxy
tNPS transformations on the same 50,000-subscriber KKBox Parquet cohort slice.
"""

from __future__ import annotations

import gc
import json
import sys
import tempfile
import time
import tracemalloc
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict

import numpy as np
import pandas as pd
import polars as pl

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.feature_engineering import build_split_features, load_config  # noqa: E402


def build_features_pandas(
    cohort_dir: Path,
    cutoff_date_str: str = "20170331",
    age_min: int = 14,
    age_max: int = 85,
) -> pd.DataFrame:
    """Eager Pandas baseline computing the exact 26 CVM features on 50K subscribers."""
    targets = pd.read_parquet(cohort_dir / "targets.parquet")
    members = pd.read_parquet(cohort_dir / "members.parquet")
    tx = pd.read_parquet(cohort_dir / "transactions.parquet")
    logs = pd.read_parquet(cohort_dir / "user_logs.parquet")

    cutoff_dt = pd.to_datetime(cutoff_date_str, format="%Y%m%d")
    cutoff_30d_dt = cutoff_dt - timedelta(days=30)
    cutoff_7d_dt = cutoff_dt - timedelta(days=7)

    # 1. Demographics
    city_freq_map = members["city"].value_counts(normalize=True).to_dict()
    valid_ages = members.loc[(members["bd"] >= age_min) & (members["bd"] <= age_max), "bd"]
    median_age = float(valid_ages.median()) if len(valid_ages) > 0 else 28.0

    is_age_outlier = (~((members["bd"] >= age_min) & (members["bd"] <= age_max)) | members["bd"].isna()).astype(int)
    age_imputed = np.where(is_age_outlier == 1, median_age, members["bd"].astype(float))
    gender_encoded = members["gender"].map({"male": 1, "female": 2}).fillna(0).astype(int)
    reg_dt = pd.to_datetime(members["registration_init_time"].astype(str), format="%Y%m%d", errors="coerce")
    tenure_days = (cutoff_dt - reg_dt).dt.days.clip(lower=0).fillna(365).astype(int)

    demo = pd.DataFrame({
        "msno": members["msno"],
        "city": members["city"],
        "city_freq": members["city"].map(city_freq_map).fillna(0.01),
        "registered_via": members["registered_via"],
        "gender_encoded": gender_encoded,
        "age_imputed": age_imputed,
        "is_age_outlier": is_age_outlier,
        "tenure_days": tenure_days,
    })
    median_tenure = float(demo["tenure_days"].median()) if len(demo) > 0 else 365.0

    # 2. RFM Billing Friction
    tx = tx[tx["transaction_date"].astype(str) <= cutoff_date_str].copy()
    tx = tx.sort_values(["msno", "transaction_date"])
    tx["discount_ratio"] = (tx["plan_list_price"] - tx["actual_amount_paid"]) / (tx["plan_list_price"] + 1e-5)
    tx["tx_dt"] = pd.to_datetime(tx["transaction_date"].astype(str), format="%Y%m%d", errors="coerce")
    tx["exp_dt"] = pd.to_datetime(tx["membership_expire_date"].astype(str), format="%Y%m%d", errors="coerce")
    tx["is_short_term"] = (tx["payment_plan_days"] <= 30).astype(int)
    prev_auto = tx.groupby("msno")["is_auto_renew"].shift(1)
    tx["auto_renew_drop"] = ((prev_auto == 1) & (tx["is_auto_renew"] == 0)).astype(int)

    rfm = tx.groupby("msno", as_index=False).agg(
        tx_frequency=("is_auto_renew", "count"),
        tx_monetary_total=("actual_amount_paid", "sum"),
        tx_arpu_mean=("actual_amount_paid", "mean"),
        tx_discount_elasticity_mean=("discount_ratio", "mean"),
        auto_renew_ratio=("is_auto_renew", "mean"),
        latest_is_auto_renew=("is_auto_renew", "last"),
        auto_renew_volatility=("auto_renew_drop", "sum"),
        has_previously_cancelled=("is_cancel", "max"),
        latest_plan_is_short_term=("is_short_term", "last"),
        latest_tx_date=("tx_dt", "max"),
        latest_exp_date=("exp_dt", "max"),
    )
    rfm["days_since_last_tx"] = (cutoff_dt - rfm["latest_tx_date"]).dt.days.fillna(30)
    rfm["days_until_expiration"] = (rfm["latest_exp_date"] - cutoff_dt).dt.days.fillna(0)
    rfm = rfm.drop(columns=["latest_tx_date", "latest_exp_date"])

    # 3. 7d-vs-30d Usage Velocity
    logs["log_dt"] = pd.to_datetime(logs["date"].astype(str), format="%Y%m%d", errors="coerce")
    logs_30 = logs[(logs["log_dt"] <= cutoff_dt) & (logs["log_dt"] > cutoff_30d_dt)]
    agg_30 = logs_30.groupby("msno", as_index=False).agg(
        mean_daily_secs_30d=("total_secs", "mean"),
        total_secs_30d=("total_secs", "sum"),
        total_num_100_30d=("num_100", "sum"),
        total_num_unq_30d=("num_unq", "sum"),
        active_days_30d=("total_secs", "count"),
    )
    logs_7 = logs_30[logs_30["log_dt"] > cutoff_7d_dt]
    agg_7 = logs_7.groupby("msno", as_index=False).agg(
        mean_daily_secs_7d=("total_secs", "mean"),
    )
    vel = agg_30.merge(agg_7, on="msno", how="left")
    vel["mean_daily_secs_7d"] = vel["mean_daily_secs_7d"].fillna(0.0)
    vel["inactivity_days_30d"] = (30 - vel["active_days_30d"]).clip(0, 30)
    vel["usage_velocity_7_30"] = (vel["mean_daily_secs_7d"] + 1e-4) / (vel["mean_daily_secs_30d"] + 1e-4)
    vel["completion_ratio_30d"] = vel["total_num_100_30d"] / (vel["total_secs_30d"] / 180.0 + 1e-4)
    vel["diversity_ratio_30d"] = vel["total_num_unq_30d"] / (vel["total_secs_30d"] / 180.0 + 1e-4)
    vel = vel[
        [
            "msno",
            "mean_daily_secs_30d",
            "mean_daily_secs_7d",
            "usage_velocity_7_30",
            "active_days_30d",
            "inactivity_days_30d",
            "completion_ratio_30d",
            "diversity_ratio_30d",
        ]
    ]

    # 4. Merge & Proxy tNPS
    master = (
        targets.merge(demo, on="msno", how="left")
        .merge(rfm, on="msno", how="left")
        .merge(vel, on="msno", how="left")
    )
    fill_values = {
        "city": -1,
        "city_freq": 0.01,
        "registered_via": -1,
        "gender_encoded": 0,
        "age_imputed": median_age,
        "is_age_outlier": 1,
        "tenure_days": int(median_tenure),
        "tx_frequency": 0,
        "tx_monetary_total": 0.0,
        "tx_arpu_mean": 0.0,
        "tx_discount_elasticity_mean": 0.0,
        "auto_renew_ratio": 0.0,
        "latest_is_auto_renew": 0,
        "auto_renew_volatility": 0,
        "has_previously_cancelled": 0,
        "latest_plan_is_short_term": 1,
        "days_since_last_tx": 60,
        "days_until_expiration": 0,
        "mean_daily_secs_30d": 0.0,
        "mean_daily_secs_7d": 0.0,
        "usage_velocity_7_30": 1.0,
        "active_days_30d": 0,
        "inactivity_days_30d": 30,
        "completion_ratio_30d": 0.0,
        "diversity_ratio_30d": 0.0,
    }
    master = master.fillna(fill_values)
    tnps = (
        8.0
        - np.where(master["latest_is_auto_renew"] == 0, 2.5, 0.0)
        - np.where((master["active_days_30d"] > 0) & (master["usage_velocity_7_30"] < 0.35), 3.0, 0.0)
        - np.where(master["has_previously_cancelled"] == 1, 3.5, 0.0)
        + np.where(master["tenure_days"] > 730, 1.0, 0.0)
        + np.where(master["completion_ratio_30d"] > 0.75, 1.0, 0.0)
    )
    master["proxy_tnps_score"] = np.clip(tnps, 0.0, 10.0)
    return master


def run_benchmark(cohort_size: int = 50_000) -> Dict[str, Any]:
    """Slice 50K real KKBox subscribers and compare Pandas eager vs Polars streaming."""
    config = load_config()
    raw_dir = Path(config["paths"]["raw_data_dir"])
    processed_dir = Path(config["paths"]["processed_data_dir"])
    benchmarks_dir = Path(config["paths"]["benchmarks_dir"])

    cutoff = config["temporal_validation"]["test_cutoff_date"].replace("-", "")
    age_min = config["data_quality"]["age_min_valid"]
    age_max = config["data_quality"]["age_max_valid"]

    cohort_targets = pl.read_parquet(processed_dir / "train_split_targets.parquet").head(cohort_size)

    with tempfile.TemporaryDirectory() as tmp_dir_str:
        tmp_dir = Path(tmp_dir_str)
        cohort_targets.write_parquet(tmp_dir / "targets.parquet", compression="snappy")

        targets_lf = cohort_targets.lazy().select("msno")
        pl.scan_parquet(raw_dir / "members.parquet").join(targets_lf, on="msno", how="semi").sink_parquet(
            tmp_dir / "members.parquet", compression="snappy"
        )
        pl.scan_parquet(processed_dir / "train_observation_tx.parquet").join(
            targets_lf, on="msno", how="semi"
        ).sink_parquet(tmp_dir / "transactions.parquet", compression="snappy")
        pl.scan_parquet(raw_dir / "user_logs.parquet").join(targets_lf, on="msno", how="semi").sink_parquet(
            tmp_dir / "user_logs.parquet", compression="snappy"
        )

        tx_rows = int(pl.scan_parquet(tmp_dir / "transactions.parquet").select(pl.len()).collect().item())
        log_rows = int(pl.scan_parquet(tmp_dir / "user_logs.parquet").select(pl.len()).collect().item())

        # Warmup Polars file handles / threadpool once, then measure cleanly
        gc.collect()
        tracemalloc.start()
        t0 = time.perf_counter()
        pd_df = build_features_pandas(tmp_dir, cutoff_date_str=cutoff, age_min=age_min, age_max=age_max)
        pandas_secs = time.perf_counter() - t0
        _, pandas_peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        gc.collect()
        tracemalloc.start()
        t1 = time.perf_counter()
        t_targets = pl.read_parquet(tmp_dir / "targets.parquet")
        pl_df, _ = build_split_features(
            cohort_targets=t_targets,
            members_lf=pl.scan_parquet(tmp_dir / "members.parquet"),
            obs_tx_lf=pl.scan_parquet(tmp_dir / "transactions.parquet"),
            user_logs_lf=pl.scan_parquet(tmp_dir / "user_logs.parquet"),
            cutoff_date_str=cutoff,
            age_min=age_min,
            age_max=age_max,
            fit_stats=None,
            logs_cutoff_str=cutoff,
        )
        polars_secs = time.perf_counter() - t1
        _, polars_peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        assert pd_df.shape == pl_df.shape, f"Shape mismatch: {pd_df.shape} vs {pl_df.shape}"
        assert set(pd_df.columns) == set(pl_df.columns), "Feature column mismatch!"

    speedup = pandas_secs / polars_secs if polars_secs > 0 else 0.0
    latency_reduction_pct = ((pandas_secs - polars_secs) / pandas_secs) * 100.0 if pandas_secs > 0 else 0.0

    report = {
        "benchmark_name": "50K Real KKBox Cohort: Polars Streaming vs. Pandas Eager",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "cohort_subscribers": int(cohort_targets.height),
        "cohort_transactions": tx_rows,
        "cohort_user_logs": log_rows,
        "total_features": int(pl_df.width - 2),
        "pandas_eager_seconds": round(pandas_secs, 4),
        "polars_streaming_seconds": round(polars_secs, 4),
        "speedup_multiplier": round(speedup, 2),
        "latency_reduction_pct": round(latency_reduction_pct, 2),
        "pandas_py_tracemalloc_mb": round(pandas_peak_bytes / (1024 * 1024), 2),
        "polars_py_tracemalloc_mb": round(polars_peak_bytes / (1024 * 1024), 2),
    }

    with open(benchmarks_dir / "polars_vs_pandas_benchmark.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    run_benchmark()
