"""Enterprise Telecom CVM Production Drift & Telemetry Monitor.

Computes Population Stability Index (PSI) between the training reference cohort
and incoming Out-of-Time (OOT) production batches to detect covariate drift before
model accuracy degrades.

PSI Decision Thresholds:
    PSI < 0.10: No significant drift
    0.10 <= PSI <= 0.25: Moderate drift (monitor closely)
    PSI > 0.25: Major drift (trigger automated retraining & shadow deployment)

Acronyms:
    PSI: Population Stability Index
    OOT: Out-of-Time
    CVM: Customer Value Management
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

import numpy as np
import polars as pl
import yaml

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("CVM.Monitoring")


def load_config(config_path: str = "configs/config.yaml") -> Dict[str, Any]:
    """Load enterprise CVM configuration."""
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def compute_psi(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    """Compute Population Stability Index (PSI) using quantile bin edges from reference data."""
    expected = np.asarray(expected, dtype=np.float64)
    actual = np.asarray(actual, dtype=np.float64)

    quantiles = np.linspace(0, 100, bins + 1)
    bin_edges = np.unique(np.percentile(expected, quantiles))
    if len(bin_edges) < 3:
        return 0.0

    bin_edges[0] = -np.inf
    bin_edges[-1] = np.inf

    exp_counts, _ = np.histogram(expected, bins=bin_edges)
    act_counts, _ = np.histogram(actual, bins=bin_edges)

    exp_pct = np.clip(exp_counts / max(1, len(expected)), 1e-4, None)
    act_pct = np.clip(act_counts / max(1, len(actual)), 1e-4, None)

    psi = float(np.sum((act_pct - exp_pct) * np.log(act_pct / exp_pct)))
    return round(psi, 5)


def run_drift_audit() -> Dict[str, Any]:
    """Run batch PSI drift check between train reference and OOT test features."""
    config = load_config()
    processed_dir = Path(config["paths"]["processed_data_dir"])
    models_dir = Path(config["paths"]["models_dir"])
    benchmarks_dir = Path(config["paths"]["benchmarks_dir"])

    with open(models_dir / "model_metadata.json", "r", encoding="utf-8") as f:
        feature_cols = json.load(f)["feature_names"]

    ref_df = pl.read_parquet(processed_dir / "train_split_features.parquet")
    oot_df = pl.read_parquet(processed_dir / "test_features.parquet")

    psi_scores: Dict[str, Dict[str, Any]] = {}
    alerts = []
    for col in feature_cols:
        psi_val = compute_psi(ref_df[col].to_numpy(), oot_df[col].to_numpy())
        status = "OK" if psi_val < 0.10 else ("MODERATE_SHIFT" if psi_val <= 0.25 else "DRIFT_ALERT")
        if status == "DRIFT_ALERT":
            alerts.append(col)
        psi_scores[col] = {"psi": psi_val, "status": status}

    report = {
        "monitoring_phase": "Phase 6: PSI Covariate Drift Audit",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "reference_rows": ref_df.height,
        "oot_rows": oot_df.height,
        "features_checked": len(feature_cols),
        "drift_alerts_count": len(alerts),
        "drift_alerts": alerts,
        "retraining_recommended": len(alerts) > 0,
        "feature_psi_breakdown": psi_scores,
    }

    with open(benchmarks_dir / "drift_monitoring_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    logger.info("PSI Drift Audit complete: %d features checked | %d alerts", len(feature_cols), len(alerts))
    return report


if __name__ == "__main__":
    run_drift_audit()
