"""Enterprise Telecom CVM Explainable AI (XAI) Engine using TreeSHAP.

Computes exact polynomial-time local Shapley attributions via `shap.TreeExplainer`
with `tree_path_dependent` perturbation for sub-5ms per-request explainability,
and generates global beeswarm importance plots for executive auditability.

Acronyms:
    XAI: Explainable Artificial Intelligence
    SHAP: SHapley Additive exPlanations
    CVM: Customer Value Management
"""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import joblib
import numpy as np
import polars as pl
import shap
import yaml

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("CVM.Explain")


def load_config(config_path: str = "configs/config.yaml") -> Dict[str, Any]:
    """Load enterprise CVM configuration."""
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


class ChurnTreeExplainer:
    """Pre-warmed TreeSHAP wrapper for low-latency local churn attributions."""

    def __init__(self, model: Any, feature_names: List[str]) -> None:
        self.feature_names = feature_names
        self.explainer = shap.TreeExplainer(
            model,
            feature_perturbation="tree_path_dependent",
        )

    def explain_instance(
        self,
        feature_vector: np.ndarray,
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """Compute top-k absolute SHAP attributions for a single subscriber row."""
        row = np.asarray(feature_vector, dtype=np.float64).reshape(1, -1)
        raw_shap = self.explainer.shap_values(row)

        # LightGBM binary classifiers may return list [neg_class, pos_class] or 2D array
        if isinstance(raw_shap, list):
            shap_vals = np.asarray(raw_shap[1][0], dtype=np.float64)
        else:
            shap_vals = np.asarray(raw_shap[0], dtype=np.float64)

        attributions = [
            {
                "feature": fname,
                "value": round(float(row[0, idx]), 4),
                "shap_value": round(float(shap_vals[idx]), 4),
            }
            for idx, fname in enumerate(self.feature_names)
        ]
        attributions.sort(key=lambda item: abs(item["shap_value"]), reverse=True)
        return attributions[:top_k]


def generate_global_shap_artifacts(sample_size: int = 500) -> Dict[str, Any]:
    """Run global TreeSHAP summary plot and single-request latency benchmark."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    config = load_config()
    processed_dir = Path(config["paths"]["processed_data_dir"])
    models_dir = Path(config["paths"]["models_dir"])
    benchmarks_dir = Path(config["paths"]["benchmarks_dir"])
    plots_dir = benchmarks_dir / "plots"
    plots_dir.mkdir(parents=True, exist_ok=True)

    with open(models_dir / "model_metadata.json", "r", encoding="utf-8") as f:
        metadata = json.load(f)
    feature_cols = metadata["feature_names"]

    champion_model = joblib.load(models_dir / "champion_lgbm.joblib")
    test_df = pl.read_parquet(processed_dir / "test_features.parquet").head(sample_size)
    X_sample = test_df.select(feature_cols).to_numpy().astype(np.float64)

    explainer_wrapper = ChurnTreeExplainer(champion_model, feature_cols)

    # 1. Global SHAP summary beeswarm
    t_global = time.perf_counter()
    shap_values = explainer_wrapper.explainer.shap_values(X_sample)
    if isinstance(shap_values, list):
        shap_matrix = np.asarray(shap_values[1], dtype=np.float64)
    else:
        shap_matrix = np.asarray(shap_values, dtype=np.float64)
    global_secs = time.perf_counter() - t_global

    plt.figure(figsize=(10, 6))
    shap.summary_plot(
        shap_matrix,
        X_sample,
        feature_names=feature_cols,
        max_display=12,
        show=False,
    )
    plt.title("Global TreeSHAP Drivers of 30-Day Telecom Churn")
    plt.tight_layout()
    plt.savefig(plots_dir / "shap_global_summary.png", dpi=180, bbox_inches="tight")
    plt.close()

    # 2. Single-instance latency benchmark (100 iterations)
    latencies_ms = []
    for idx in range(100):
        t0 = time.perf_counter()
        explainer_wrapper.explain_instance(X_sample[idx], top_k=3)
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)

    mean_abs_shap = np.abs(shap_matrix).mean(axis=0)
    top_global = sorted(
        [
            {"feature": f, "mean_abs_shap": round(float(v), 4)}
            for f, v in zip(feature_cols, mean_abs_shap)
        ],
        key=lambda x: x["mean_abs_shap"],
        reverse=True,
    )[:10]

    report = {
        "pipeline_phase": "Phase 4: TreeSHAP Explainability",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "sample_size_global": int(X_sample.shape[0]),
        "global_shap_compute_seconds": round(global_secs, 4),
        "single_request_shap_p50_ms": round(float(np.percentile(latencies_ms, 50)), 3),
        "single_request_shap_p95_ms": round(float(np.percentile(latencies_ms, 95)), 3),
        "top_10_global_drivers": top_global,
    }

    with open(benchmarks_dir / "shap_benchmark.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    logger.info(
        "Phase 4 TreeSHAP complete -> P50=%.2fms | P95=%.2fms | Top driver=%s",
        report["single_request_shap_p50_ms"],
        report["single_request_shap_p95_ms"],
        top_global[0]["feature"],
    )
    return report


if __name__ == "__main__":
    generate_global_shap_artifacts()
