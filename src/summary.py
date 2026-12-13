"""Shared project telemetry & executive summary loader for CLI and FastAPI UI."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

import yaml

ROOT = Path(__file__).resolve().parent.parent


def _read_json(path: Path) -> Dict[str, Any]:
    """Read a JSON artifact safely, returning an empty dict if missing."""
    if not path.exists():
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_project_summary(root_dir: Path | None = None) -> Dict[str, Any]:
    """Aggregate verified benchmarks, model metadata, and plots into one payload."""
    base = root_dir or ROOT
    benchmarks_dir = base / "benchmarks"
    models_dir = base / "models"
    plots_dir = benchmarks_dir / "plots"

    config_path = base / "configs" / "config.yaml"
    config: Dict[str, Any] = {}
    if config_path.exists():
        with open(config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f) or {}

    plots = sorted([p.name for p in plots_dir.glob("*.png")]) if plots_dir.exists() else []

    return {
        "project": {
            "name": config.get("system", {}).get("project_name", "telecom-cvm-retention"),
            "version": config.get("system", {}).get("version", "1.0.0"),
            "huggingface_repo": config.get("huggingface", {}).get("repo_id", "athrvmrjkr/telecom-cvm-kkbox"),
            "economics": config.get("business_utility", {}),
        },
        "model_metadata": _read_json(models_dir / "model_metadata.json"),
        "data_pipeline": _read_json(benchmarks_dir / "data_pipeline_benchmark.json"),
        "feature_engineering": _read_json(benchmarks_dir / "feature_engineering_benchmark.json"),
        "polars_vs_pandas": _read_json(benchmarks_dir / "polars_vs_pandas_benchmark.json"),
        "training": _read_json(benchmarks_dir / "training_benchmark.json"),
        "evaluation": _read_json(benchmarks_dir / "evaluation_metrics.json"),
        "temporal_ablation": _read_json(benchmarks_dir / "temporal_ablation_benchmark.json"),
        "shap": _read_json(benchmarks_dir / "shap_benchmark.json"),
        "api_latency": _read_json(benchmarks_dir / "api_latency_benchmark.json"),
        "drift_monitoring": _read_json(benchmarks_dir / "drift_monitoring_report.json"),
        "available_plots": plots,
    }
