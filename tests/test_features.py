"""Unit tests for the CVM Domain Feature Engineering Pipeline.

Acronyms:
    CVM: Customer Value Management
    RFM: Recency, Frequency, Monetary
"""

from pathlib import Path

import polars as pl
import pytest

from src.feature_engineering import (
    extract_demographic_features,
    extract_transaction_rfm_features,
    extract_usage_velocity_features,
    load_config,
)


@pytest.fixture
def sample_members() -> pl.DataFrame:
    """Fixture providing raw member demographic records with realistic anomalies."""
    return pl.DataFrame({
        "msno": ["user_1", "user_2", "user_3"],
        "city": [1, 5, 13],
        "bd": [28, -5, 105],  # user_2 and user_3 are outliers
        "gender": ["male", "female", None],
        "registered_via": [3, 4, 7],
        "registration_init_time": ["20160101", "20150615", "20140220"],
    })


@pytest.fixture
def sample_transactions() -> pl.DataFrame:
    """Fixture providing historical billing transactions strictly <= cutoff."""
    return pl.DataFrame({
        "msno": ["user_1", "user_1", "user_2"],
        "payment_method_id": [38, 38, 41],
        "payment_plan_days": [30, 30, 180],
        "plan_list_price": [149, 149, 894],
        "actual_amount_paid": [149, 119, 894],  # user_1 had a discount
        "is_auto_renew": [1, 0, 1],  # user_1 auto-renew transitioned
        "transaction_date": ["20170115", "20170215", "20170201"],
        "membership_expire_date": ["20170215", "20170315", "20170801"],
        "is_cancel": [0, 0, 0],
    })


@pytest.fixture
def sample_logs() -> pl.DataFrame:
    """Fixture providing daily streaming/telemetry engagement logs."""
    return pl.DataFrame({
        "msno": ["user_1", "user_1", "user_2"],
        "date": ["20170227", "20170210", "20170220"],
        "total_secs": [1200.0, 3600.0, 1800.0],
        "num_100": [6, 18, 9],
        "num_unq": [4, 12, 6],
    })


def test_demographic_outlier_sanitization(sample_members: pl.DataFrame) -> None:
    """Verify that age outliers (<14 or >85) are flagged and imputed with the cohort median."""
    features = extract_demographic_features(sample_members, cutoff_date_str="20170228")

    assert features.height == 3
    # user_1 is valid (28), user_2 (-5) and user_3 (105) must be flagged
    outlier_flags = features.filter(pl.col("msno") != "user_1")["is_age_outlier"].to_list()
    assert all(flag == 1 for flag in outlier_flags)
    assert features.filter(pl.col("msno") == "user_1")["is_age_outlier"][0] == 0

    # Imputed age should be 28 (the only valid age in this fixture)
    assert features.filter(pl.col("msno") == "user_2")["age_imputed"][0] == 28.0

    # Tenure must be positive and non-null
    assert all(t > 0 for t in features["tenure_days"].to_list())


def test_rfm_transaction_friction(sample_transactions: pl.DataFrame) -> None:
    """Verify RFM aggregations, discount elasticity, and auto-renew tracking."""
    rfm = extract_transaction_rfm_features(sample_transactions, cutoff_date_str="20170228")

    assert rfm.height == 2  # 2 unique users

    user1_rfm = rfm.filter(pl.col("msno") == "user_1")
    assert user1_rfm["tx_frequency"][0] == 2
    assert user1_rfm["tx_monetary_total"][0] == 268  # 149 + 119
    assert user1_rfm["latest_is_auto_renew"][0] == 0  # latest transaction had auto_renew = 0
    assert user1_rfm["days_since_last_tx"][0] == 13  # 2017-02-28 - 2017-02-15 = 13 days


def test_usage_velocity_7_vs_30(sample_logs: pl.DataFrame) -> None:
    """Verify the 7d-vs-30d Usage Velocity ratio calculation."""
    velocity = extract_usage_velocity_features(sample_logs, cutoff_date_str="20170228")

    assert velocity.height == 2
    assert "usage_velocity_7_30" in velocity.columns
    assert "inactivity_days_30d" in velocity.columns

    # user_1 has logs on 20170227 (within last 7 days) and 20170210 (within last 30 days)
    u1_velocity = velocity.filter(pl.col("msno") == "user_1")["usage_velocity_7_30"][0]
    assert u1_velocity > 0.0


def test_processed_feature_matrix_exists() -> None:
    """Verify that the production Parquet feature store exists on disk and has valid dimensions."""
    config = load_config()
    feature_file = Path(config["paths"]["processed_data_dir"]) / "train_features.parquet"

    assert feature_file.exists(), f"Feature file {feature_file} was not generated."
    df = pl.read_parquet(feature_file)

    assert df.height == 50000
    assert df.width == 25
    assert "is_churn" in df.columns
    assert "usage_velocity_7_30" in df.columns
    assert "tx_arpu_mean" in df.columns
    assert df["is_churn"].null_count() == 0
