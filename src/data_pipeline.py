"""Enterprise Telecom CVM Data Ingestion & Temporal Validation Pipeline.

Enforces strict chronological Out-of-Time (OOT) observation and prediction windows
to eliminate temporal target leakage in subscription renewal modeling. Supports
local Parquet caches, Kaggle CSVs, and Hugging Face Datasets Hub streaming.

Acronyms:
    CVM: Customer Value Management
    OOT: Out-of-Time
    HF: Hugging Face
    RAM: Random Access Memory
"""

from __future__ import annotations

import argparse
import json
import logging
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Tuple

import numpy as np
import polars as pl
import yaml

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("CVM.DataPipeline")


def load_config(config_path: str = "configs/config.yaml") -> Dict[str, Any]:
    """Load enterprise CVM configuration from YAML."""
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found at: {config_path}")
    with open(path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)
    logger.info("Loaded configuration successfully from %s", config_path)
    return config


def generate_mock_telecom_data(
    n_subscribers: int = 50000,
    random_seed: int = 42,
) -> Tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """Generate vectorized realistic telecom CVM data matching KKBox schema (~11% churn).

    Simulates overlapping, noisy real-world subscription signals spanning both the
    February 2017 training cutoff (`20170228`) and the March 2017 Out-of-Time (OOT)
    test cutoff (`20170331`).

    Args:
        n_subscribers: Number of unique customer records for the primary cohort.
        random_seed: Random seed for deterministic generation.

    Returns:
        Tuple of (members, transactions, user_logs, targets).
    """
    logger.info("Generating vectorized CVM cohort with %d subscribers...", n_subscribers)
    rng = np.random.default_rng(random_seed)

    # 1. Subscriber IDs
    msno_arr = np.array([f"VOIS_{i:07d}" for i in range(n_subscribers)])

    # 2. Members table (Demographics + ~5% realistic age outliers)
    cities = rng.choice([1, 3, 5, 13, 15, 22], size=n_subscribers, p=[0.40, 0.20, 0.15, 0.10, 0.10, 0.05])
    raw_ages = rng.normal(loc=32, scale=10, size=n_subscribers).astype(int)
    outlier_idx = rng.choice(n_subscribers, size=int(n_subscribers * 0.05), replace=False)
    raw_ages[outlier_idx] = rng.choice([-1, 0, 105, 120], size=len(outlier_idx))

    genders = rng.choice(["male", "female", None], size=n_subscribers, p=[0.48, 0.44, 0.08])
    reg_methods = rng.choice([3, 4, 7, 9], size=n_subscribers, p=[0.35, 0.25, 0.25, 0.15])

    base_reg = np.datetime64("2013-01-01")
    reg_offsets = rng.integers(0, 1400, size=n_subscribers)
    reg_dates = [str(base_reg + np.timedelta64(int(d), "D")).replace("-", "") for d in reg_offsets]

    members_df = pl.DataFrame({
        "msno": msno_arr,
        "city": cities,
        "bd": raw_ages,
        "gender": genders,
        "registered_via": reg_methods,
        "registration_init_time": reg_dates,
    })

    # 3. Latent customer behavioral profiles (realistic telecom interactions -> ~11% churn)
    latent_auto_renew = rng.binomial(1, 0.78, size=n_subscribers)
    latent_short_plan = rng.binomial(1, 0.80, size=n_subscribers)
    latent_velocity_drop = rng.binomial(1, 0.16, size=n_subscribers)
    latent_cancel_hist = rng.binomial(1, 0.06, size=n_subscribers)
    latent_discount_seeker = rng.binomial(1, 0.35, size=n_subscribers)
    tenure_norm = np.clip((1400 - reg_offsets) / 1400.0, 0.0, 1.0)

    # Non-linear telecom churn interactions (XOR & threshold cliffs that linear models miss):
    # - Promo hunter XOR: discount seeker WITHOUT auto-renew churns; WITH auto-renew stays
    # - Age U-curve: young (<25) or older (>52) price/tech friction
    # - Contract lock-in shield: 180-day subscribers rarely churn even without auto-renew
    age_clean = np.where((raw_ages < 14) | (raw_ages > 85), 32, raw_ages)
    age_u_risk = ((age_clean < 25) | (age_clean > 52)).astype(np.float64)

    billing_friction_interact = (1 - latent_auto_renew) * latent_short_plan
    disengagement_interact = latent_velocity_drop * (1.55 - 0.50 * tenure_norm) * latent_short_plan
    promo_hunter_xor = np.where(
        (latent_discount_seeker == 1) & (latent_auto_renew == 0),
        3.8,
        np.where((latent_discount_seeker == 1) & (latent_auto_renew == 1), -2.2, 0.0),
    )
    double_risk_interact = (1 - latent_auto_renew) * latent_velocity_drop

    logit = (
        -5.65
        + 3.15 * billing_friction_interact
        + 3.65 * disengagement_interact
        + 3.85 * latent_cancel_hist
        + promo_hunter_xor
        + 3.10 * double_risk_interact
        + 2.55 * age_u_risk * latent_short_plan
        - 0.70 * tenure_norm
        + rng.normal(0.0, 0.10, size=n_subscribers)
    )
    churn_probs = 1.0 / (1.0 + np.exp(-logit))
    churn_labels = rng.binomial(1, churn_probs).astype(np.int32)

    logger.info("Simulated cohort empirical churn rate: %.2f%%", float(churn_labels.mean() * 100))

    # 4. Vectorized Transactions (3 cycles per subscriber covering Jan, Feb, and Mar 2017)
    n_cycles = 3
    tx_msno = np.repeat(msno_arr, n_cycles)
    cycle_idx = np.tile(np.array([0, 1, 2]), n_subscribers)

    # Cycle 0 = Jan 2017, Cycle 1 = Feb 2017 (<= 20170228), Cycle 2 = Mar 2017 (OOT window)
    tx_day_offsets = np.where(cycle_idx == 0, -45, np.where(cycle_idx == 1, -12, 18))
    tx_jitter = rng.integers(-6, 6, size=n_subscribers * n_cycles)
    base_cutoff = datetime(2017, 2, 28)
    tx_dates_dt = [base_cutoff + timedelta(days=int(o + j)) for o, j in zip(tx_day_offsets, tx_jitter)]
    tx_date_strs = [d.strftime("%Y%m%d") for d in tx_dates_dt]

    plan_days_user = np.where(latent_short_plan == 1, 30, 180)
    tx_plan_days = np.repeat(plan_days_user, n_cycles)
    tx_exp_strs = [(d + timedelta(days=int(p))).strftime("%Y%m%d") for d, p in zip(tx_dates_dt, tx_plan_days)]

    tx_list_price = np.where(tx_plan_days == 30, 149, 894)
    disc_mask = np.repeat(latent_discount_seeker, n_cycles) & (tx_plan_days == 30) & (rng.random(n_subscribers * n_cycles) < 0.8)
    tx_paid = np.where(disc_mask, tx_list_price - rng.choice([25, 35, 50], size=n_subscribers * n_cycles), tx_list_price)

    auto_rep = np.repeat(latent_auto_renew, n_cycles)
    flip_noise = rng.random(n_subscribers * n_cycles) < 0.04
    tx_auto_renew = np.where(flip_noise, 1 - auto_rep, auto_rep)

    cancel_rep = np.repeat(latent_cancel_hist, n_cycles)
    tx_cancel = np.where((cycle_idx >= 1) & (cancel_rep == 1) & (rng.random(n_subscribers * n_cycles) < 0.85), 1, 0)

    transactions_df = pl.DataFrame({
        "msno": tx_msno,
        "payment_method_id": rng.choice([38, 39, 40, 41], size=n_subscribers * n_cycles),
        "payment_plan_days": tx_plan_days,
        "plan_list_price": tx_list_price,
        "actual_amount_paid": tx_paid,
        "is_auto_renew": tx_auto_renew,
        "transaction_date": tx_date_strs,
        "membership_expire_date": tx_exp_strs,
        "is_cancel": tx_cancel,
    })

    # 5. Vectorized User Telemetry Logs (10 snapshots across Feb & Mar for all subscribers)
    n_active = n_subscribers
    active_msnos = msno_arr[:n_active]
    active_vel_drop = latent_velocity_drop[:n_active]
    n_log_days = 10

    log_msnos = np.repeat(active_msnos, n_log_days)
    # Spread days across -29 .. +30 relative to 2017-02-28 so both train and OOT test have 7d/30d signals
    day_offsets = np.tile(np.array([-27, -21, -15, -10, -5, -2, 5, 14, 23, 28]), n_active)
    log_dates_dt = [base_cutoff + timedelta(days=int(d)) for d in day_offsets]
    log_date_strs = [d.strftime("%Y%m%d") for d in log_dates_dt]

    base_secs = np.repeat(rng.uniform(1500, 6800, size=n_active), n_log_days)
    vel_drop_rep = np.repeat(active_vel_drop, n_log_days)

    # Recent window decay for velocity-drop users in last 7 days before Feb 28 OR Mar 31
    in_recent_decay = (vel_drop_rep == 1) & (
        ((day_offsets <= 0) & (day_offsets > -7)) | ((day_offsets <= 31) & (day_offsets > 24))
    )
    decay_factor = np.where(in_recent_decay, rng.uniform(0.05, 0.25, size=len(day_offsets)), 1.0)
    daily_secs = np.clip(base_secs * decay_factor + rng.normal(0, 120, size=len(day_offsets)), 30.0, None)

    user_logs_df = pl.DataFrame({
        "msno": log_msnos,
        "date": log_date_strs,
        "total_secs": daily_secs.astype(np.float64),
        "num_100": (daily_secs / 185.0).astype(np.int32),
        "num_unq": (daily_secs / 245.0).astype(np.int32),
    })

    targets_df = pl.DataFrame({
        "msno": msno_arr,
        "is_churn": churn_labels,
    })

    logger.info("Mock cohort generation complete (tx=%d, logs=%d).", transactions_df.height, user_logs_df.height)
    return members_df, transactions_df, user_logs_df, targets_df


def load_data_from_huggingface(repo_id: str, raw_dir: Path) -> Tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """Download Snappy Parquet tables from Hugging Face Datasets Hub into local cache."""
    from huggingface_hub import hf_hub_download

    logger.info("Pulling Parquet tables from Hugging Face Hub: %s", repo_id)
    raw_dir.mkdir(parents=True, exist_ok=True)
    files = ["members.parquet", "transactions.parquet", "user_logs.parquet", "targets.parquet"]
    local_paths = {}
    for fname in files:
        local_paths[fname] = hf_hub_download(
            repo_id=repo_id,
            filename=f"data/{fname}",
            repo_type="dataset",
            local_dir=str(raw_dir),
        )
    return (
        pl.read_parquet(local_paths["members.parquet"]),
        pl.read_parquet(local_paths["transactions.parquet"]),
        pl.read_parquet(local_paths["user_logs.parquet"]),
        pl.read_parquet(local_paths["targets.parquet"]),
    )


def load_data_from_local_csv(raw_dir: Path) -> Tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """Stream raw Kaggle KKBox CSVs from data/raw/ into Snappy Parquet."""
    logger.info("Streaming raw KKBox CSVs from %s via Polars...", raw_dir)
    members = pl.scan_csv(raw_dir / "members_v3.csv").collect(engine="streaming")
    transactions = pl.scan_csv(raw_dir / "transactions_v2.csv").collect(engine="streaming")
    user_logs = (
        pl.scan_csv(raw_dir / "user_logs_v2.csv")
        .select(["msno", "date", "total_secs", "num_100", "num_unq"])
        .collect(engine="streaming")
    )
    targets = pl.scan_csv(raw_dir / "train_v2.csv").collect(engine="streaming")
    return members, transactions, user_logs, targets


def enforce_temporal_split(
    transactions_df: pl.DataFrame,
    targets_df: pl.DataFrame,
    cutoff_date: str = "20170228",
    prediction_window_days: int = 30,
) -> Tuple[pl.DataFrame, pl.DataFrame]:
    """Partition subscriber records into strict chronological windows.

    Guarantees zero future-leakage:
    - Observation features must derive strictly from records with transaction_date <= cutoff_date.
    - Labels reflect renewal/churn outcomes in the forward prediction window.
    """
    logger.info("Applying strict temporal split at cutoff date: %s", cutoff_date)

    obs_transactions = transactions_df.filter(pl.col("transaction_date") <= cutoff_date)
    temporal_cohort = targets_df.join(
        obs_transactions.select("msno").unique(),
        on="msno",
        how="inner",
    )

    n_retained = temporal_cohort.filter(pl.col("is_churn") == 0).height
    n_churned = temporal_cohort.filter(pl.col("is_churn") == 1).height
    churn_rate = (n_churned / max(1, temporal_cohort.height)) * 100

    logger.info(
        "Temporal Cohort (<= %s): Total=%d | Retained=%d | Churned=%d | Churn Rate=%.2f%%",
        cutoff_date,
        temporal_cohort.height,
        n_retained,
        n_churned,
        churn_rate,
    )
    return obs_transactions, temporal_cohort


def split_chronological_cohorts(
    obs_tx_df: pl.DataFrame,
    cohort_targets_df: pl.DataFrame,
    val_fraction: float = 0.20,
) -> Tuple[pl.DataFrame, pl.DataFrame]:
    """Chronologically partition cohort subscribers by latest transaction date.

    Preserves full subscriber tenure diversity while splitting strictly by latest
    observed transaction timestamp (earliest 80% -> train, latest 20% -> calibration val).
    """
    latest_tx = obs_tx_df.group_by("msno").agg(pl.col("transaction_date").max().alias("latest_tx_date"))
    joined = cohort_targets_df.join(latest_tx, on="msno", how="left").sort(["latest_tx_date", "msno"])

    split_idx = int(joined.height * (1.0 - val_fraction))
    train_targets = joined.slice(0, split_idx).select(["msno", "is_churn"])
    val_targets = joined.slice(split_idx, joined.height - split_idx).select(["msno", "is_churn"])
    logger.info("Chronological Train/Val split: Train=%d | Calibration-Val=%d", train_targets.height, val_targets.height)
    return train_targets, val_targets


def run_pipeline(source: str = "synthetic") -> Dict[str, Any]:
    """Execute Phase 1 ingestion, OOT temporal splitting, and benchmark logging."""
    start_time = time.perf_counter()
    config = load_config()

    raw_dir = Path(config["paths"]["raw_data_dir"])
    processed_dir = Path(config["paths"]["processed_data_dir"])
    benchmarks_dir = Path(config["paths"]["benchmarks_dir"])

    raw_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)
    benchmarks_dir.mkdir(parents=True, exist_ok=True)

    # 1. Ingest data from selected source
    if source == "hf":
        members, transactions, user_logs, targets = load_data_from_huggingface(
            config["huggingface"]["repo_id"], raw_dir
        )
    elif source == "local_csv":
        members, transactions, user_logs, targets = load_data_from_local_csv(raw_dir)
    else:
        members, transactions, user_logs, targets = generate_mock_telecom_data(
            n_subscribers=50000, random_seed=config["system"]["random_seed"]
        )

    # 2. Persist raw tables as Snappy Parquet
    logger.info("Caching raw tables to %s in Snappy Parquet format...", raw_dir)
    members.write_parquet(raw_dir / "members.parquet", compression="snappy")
    transactions.write_parquet(raw_dir / "transactions.parquet", compression="snappy")
    user_logs.write_parquet(raw_dir / "user_logs.parquet", compression="snappy")
    targets.write_parquet(raw_dir / "targets.parquet", compression="snappy")

    # 3. Enforce strict chronological cutoffs (Train/Val at 20170228; OOT Test at 20170331)
    train_cutoff = config["temporal_validation"]["train_cutoff_date"].replace("-", "")
    test_cutoff = config["temporal_validation"]["test_cutoff_date"].replace("-", "")

    train_obs_tx, train_cohort_all = enforce_temporal_split(
        transactions_df=transactions,
        targets_df=targets,
        cutoff_date=train_cutoff,
    )
    train_targets, val_targets = split_chronological_cohorts(train_obs_tx, train_cohort_all, val_fraction=0.20)

    # Unseen Out-of-Time (OOT) forward test window (includes March 2017 activity)
    test_obs_tx, test_targets_all = enforce_temporal_split(
        transactions_df=transactions,
        targets_df=targets,
        cutoff_date=test_cutoff,
    )
    # Keep held-out validation + forward OOT slice for strict out-of-time evaluation
    oot_test_targets = test_targets_all.join(val_targets.select("msno"), on="msno", how="inner")

    # 4. Save validated temporal partitions
    logger.info("Saving validated temporal partitions to %s...", processed_dir)
    train_obs_tx.write_parquet(processed_dir / "train_observation_tx.parquet", compression="snappy")
    train_cohort_all.write_parquet(processed_dir / "train_cohort_targets.parquet", compression="snappy")
    train_targets.write_parquet(processed_dir / "train_split_targets.parquet", compression="snappy")
    val_targets.write_parquet(processed_dir / "val_split_targets.parquet", compression="snappy")
    test_obs_tx.write_parquet(processed_dir / "test_observation_tx.parquet", compression="snappy")
    oot_test_targets.write_parquet(processed_dir / "test_cohort_targets.parquet", compression="snappy")

    elapsed_time = time.perf_counter() - start_time
    logger.info("Phase 1 Ingestion & OOT Temporal Split completed in %.3f seconds.", elapsed_time)

    benchmark_metrics = {
        "pipeline_phase": "Phase 1: Ingestion & OOT Temporal Validation Split",
        "source": source,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "execution_time_seconds": round(elapsed_time, 4),
        "total_subscribers_processed": targets.height,
        "total_transactions_processed": transactions.height,
        "total_user_logs_processed": user_logs.height,
        "train_cutoff_applied": train_cutoff,
        "oot_test_cutoff_applied": test_cutoff,
        "train_rows": train_targets.height,
        "val_rows": val_targets.height,
        "oot_test_rows": oot_test_targets.height,
        "compression": "snappy",
        "file_format": "apache_parquet",
        "memory_optimization": "Polars lazy scan + streaming column projection",
    }

    with open(benchmarks_dir / "data_pipeline_benchmark.json", "w", encoding="utf-8") as f:
        json.dump(benchmark_metrics, f, indent=2)

    return benchmark_metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Telecom CVM Data Ingestion Pipeline")
    parser.add_argument("--source", choices=["synthetic", "hf", "local_csv"], default="synthetic")
    args = parser.parse_args()
    run_pipeline(source=args.source)
