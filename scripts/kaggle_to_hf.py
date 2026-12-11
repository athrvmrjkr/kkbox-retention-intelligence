"""Cloud Ingestion Utility: Kaggle KKBox (21M+ rows) -> Hugging Face Datasets Hub.

Designed to run inside a free Kaggle Notebook attached to:
`https://www.kaggle.com/c/kkbox-churn-prediction-challenge/data`

Uses Polars lazy streaming (`scan_csv` -> `sink_parquet`) to convert multi-gigabyte
CSV/7z files into Snappy-compressed Apache Parquet and upload directly to Hugging Face
Hub (`athrvmrjkr/telecom-cvm-kkbox`) without downloading raw CSVs locally.

Acronyms:
    HF: Hugging Face
    CSV: Comma-Separated Values
"""

from __future__ import annotations

import logging
import os
import subprocess
from pathlib import Path

import polars as pl
from huggingface_hub import HfApi

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("CVM.KaggleToHF")

KAGGLE_INPUT_ROOT = Path("/kaggle/input")
WORK_DIR = Path("/kaggle/working/parquet_export")
HF_REPO_ID = os.getenv("HF_DATASET_REPO", "athrvmrjkr/telecom-cvm-kkbox")

TX_COLS = [
    "msno",
    "payment_method_id",
    "payment_plan_days",
    "plan_list_price",
    "actual_amount_paid",
    "is_auto_renew",
    "transaction_date",
    "membership_expire_date",
    "is_cancel",
]


def resolve_csv(filename: str, extract_dir: Path) -> Path:
    """Locate a raw CSV in Kaggle input or extract it from its .7z archive."""
    direct = next(KAGGLE_INPUT_ROOT.rglob(filename), None)
    if direct is not None:
        return direct

    extracted = next(extract_dir.rglob(filename), None)
    if extracted is not None:
        return extracted

    archive = next(KAGGLE_INPUT_ROOT.rglob(f"{filename}.7z"), None)
    if archive is None:
        raise FileNotFoundError(f"Could not find {filename} or {filename}.7z under {KAGGLE_INPUT_ROOT}")

    logger.info("Extracting %s -> %s...", archive, extract_dir)
    # Use `7z e` to flatten nested archive folders (e.g. data/churn_comp_refresh/)
    subprocess.run(["7z", "e", str(archive), f"-o{extract_dir}", "-y"], check=True)
    extracted = next(extract_dir.rglob(filename), None)
    if extracted is None:
        raise FileNotFoundError(f"Extracted {archive} but could not find {filename} in {extract_dir}")
    return extracted


def cleanup_extracted(csv_path: Path, extract_dir: Path) -> None:
    """Delete temporary extracted CSVs to stay well within Kaggle's 20GB disk cap."""
    if extract_dir in csv_path.parents and csv_path.exists():
        csv_path.unlink()


def convert_and_push_to_hf(hf_token: str | None = None) -> None:
    """Stream-convert KKBox tables to Snappy Parquet and upload to Hugging Face Hub."""
    token = hf_token or os.getenv("HF_TOKEN")
    if not token:
        try:
            from kaggle_secrets import UserSecretsClient  # type: ignore

            token = UserSecretsClient().get_secret("HF_TOKEN")
        except Exception as exc:
            raise ValueError("Set HF_TOKEN via Kaggle Secrets, env var, or hf_token argument.") from exc

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    extracted_dir = WORK_DIR / "extracted"
    extracted_dir.mkdir(parents=True, exist_ok=True)

    # 1. Targets (train_v2.csv)
    train_csv = resolve_csv("train_v2.csv", extracted_dir)
    pl.scan_csv(train_csv, schema_overrides={"msno": pl.String}).select(
        ["msno", "is_churn"]
    ).sink_parquet(WORK_DIR / "targets.parquet", compression="snappy")
    cleanup_extracted(train_csv, extracted_dir)

    # 2. Members (members_v3.csv) - keep registration_init_time as String (%Y%m%d)
    members_csv = resolve_csv("members_v3.csv", extracted_dir)
    pl.scan_csv(
        members_csv,
        schema_overrides={"msno": pl.String, "gender": pl.String, "registration_init_time": pl.String},
    ).select(["msno", "city", "bd", "gender", "registered_via", "registration_init_time"]).sink_parquet(
        WORK_DIR / "members.parquet", compression="snappy"
    )
    cleanup_extracted(members_csv, extracted_dir)

    # 3. Transactions (combine transactions.csv [21.5M] + transactions_v2.csv [1.4M] if both exist)
    tx_schema = {
        "msno": pl.String,
        "transaction_date": pl.String,
        "membership_expire_date": pl.String,
    }
    tx_paths = [resolve_csv("transactions_v2.csv", extracted_dir)]
    try:
        tx_paths.insert(0, resolve_csv("transactions.csv", extracted_dir))
    except FileNotFoundError:
        logger.warning("transactions.csv not found; exporting transactions_v2.csv only.")

    tx_lf = pl.concat([pl.scan_csv(p, schema_overrides=tx_schema).select(TX_COLS) for p in tx_paths])
    tx_lf.sink_parquet(WORK_DIR / "transactions.parquet", compression="snappy")
    for p in tx_paths:
        cleanup_extracted(p, extracted_dir)

    # 4. Daily-aggregated user telemetry (user_logs_v2.csv) preserving date for 7d/30d velocity
    logs_csv = resolve_csv("user_logs_v2.csv", extracted_dir)
    (
        pl.scan_csv(logs_csv, schema_overrides={"msno": pl.String, "date": pl.String})
        .select(["msno", "date", "total_secs", "num_100", "num_unq"])
        .filter(pl.col("total_secs") > 0)
        .group_by(["msno", "date"])
        .agg([
            pl.col("total_secs").sum().cast(pl.Float64),
            pl.col("num_100").sum().cast(pl.Int64),
            pl.col("num_unq").sum().cast(pl.Int64),
        ])
        .sink_parquet(WORK_DIR / "user_logs.parquet", compression="snappy")
    )
    cleanup_extracted(logs_csv, extracted_dir)

    # 5. Upload Parquet artifacts to Hugging Face Datasets Hub
    api = HfApi(token=token)
    api.create_repo(repo_id=HF_REPO_ID, repo_type="dataset", exist_ok=True)

    for pq_file in sorted(WORK_DIR.glob("*.parquet")):
        size_mb = pq_file.stat().st_size / (1024 * 1024)
        logger.info("Uploading %s (%.1f MB) to hf://datasets/%s...", pq_file.name, size_mb, HF_REPO_ID)
        api.upload_file(
            path_or_fileobj=str(pq_file),
            path_in_repo=f"data/{pq_file.name}",
            repo_id=HF_REPO_ID,
            repo_type="dataset",
        )

    logger.info("All KKBox Parquet files pushed to https://huggingface.co/datasets/%s", HF_REPO_ID)


if __name__ == "__main__":
    convert_and_push_to_hf()
