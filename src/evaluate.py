"""Enterprise Telecom CVM Model Evaluation, Calibration Audit & Cost-Utility Optimization.

Evaluates Baseline vs. Raw Champion vs. Isotonic-Calibrated Champion strictly on
the unseen Out-of-Time (OOT) test cohort (`test_features.parquet`).

Computes:
    - PR-AUC (Precision-Recall Area Under Curve) + 95% Bootstrap Confidence Interval
    - ROC-AUC (Receiver Operating Characteristic Area Under Curve)
    - Brier Score (Probability Calibration Reliability)
    - Slice-based Error Analysis across subscriber segments
    - Cost-Utility Decision Threshold Optimization (T*) maximizing Net Retained Revenue

Acronyms:
    PR-AUC: Precision-Recall Area Under Curve
    ROC-AUC: Receiver Operating Characteristic Area Under Curve
    OOT: Out-of-Time
    CLV: Customer Lifetime Value
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Tuple

os.environ.setdefault("LOKY_MAX_CPU_COUNT", str(os.cpu_count() or 4))

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import polars as pl
import yaml
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    precision_recall_curve,
    roc_auc_score,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("CVM.Evaluate")


def load_config(config_path: str = "configs/config.yaml") -> Dict[str, Any]:
    """Load enterprise CVM configuration."""
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def bootstrap_pr_auc_ci(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    n_bootstrap: int = 200,
    seed: int = 42,
) -> Tuple[float, float]:
    """Compute 95% empirical bootstrap confidence interval for PR-AUC."""
    rng = np.random.default_rng(seed)
    n = len(y_true)
    scores = []
    for _ in range(n_bootstrap):
        idx = rng.integers(0, n, size=n)
        if y_true[idx].sum() == 0:
            continue
        scores.append(average_precision_score(y_true[idx], y_prob[idx]))
    lower = float(np.percentile(scores, 2.5))
    upper = float(np.percentile(scores, 97.5))
    return round(lower, 4), round(upper, 4)


def optimize_cost_utility_threshold(
    y_true: np.ndarray,
    y_prob: np.ndarray,
    clv: float,
    retention_rate: float,
    offer_cost: float,
) -> Dict[str, Any]:
    """Sweep thresholds in [0.05, 0.95] to maximize Net Retained Revenue.

    Formula:
        Net Profit(T) = TP(T) * (CLV * retention_rate - offer_cost) - FP(T) * offer_cost
    """
    thresholds = np.round(np.arange(0.05, 0.96, 0.01), 2)
    net_profits = []
    gain_per_tp = clv * retention_rate - offer_cost

    for t in thresholds:
        preds = (y_prob >= t).astype(np.int32)
        tn, fp, fn, tp = confusion_matrix(y_true, preds, labels=[0, 1]).ravel()
        profit = float(tp * gain_per_tp - fp * offer_cost)
        net_profits.append(profit)

    best_idx = int(np.argmax(net_profits))
    t_star = float(thresholds[best_idx])
    max_profit = float(net_profits[best_idx])

    # Baseline comparisons: default T=0.50 and Treat-All
    default_idx = int(np.argmin(np.abs(thresholds - 0.50)))
    profit_at_050 = float(net_profits[default_idx])
    total_pos = int(y_true.sum())
    total_neg = int((1 - y_true).sum())
    profit_treat_all = float(total_pos * gain_per_tp - total_neg * offer_cost)

    return {
        "optimal_threshold_t_star": t_star,
        "max_net_retained_profit": round(max_profit, 2),
        "profit_at_default_0_50": round(profit_at_050, 2),
        "profit_treat_everyone": round(profit_treat_all, 2),
        "profit_lift_vs_default_0_50": round(max_profit - profit_at_050, 2),
        "thresholds": thresholds.tolist(),
        "profits": [round(p, 2) for p in net_profits],
    }


def compute_slice_metrics(
    test_df: pl.DataFrame,
    y_true: np.ndarray,
    y_prob: np.ndarray,
) -> Dict[str, Dict[str, Any]]:
    """Run slice-based error analysis across key telecom CVM subpopulations."""
    slices: Dict[str, np.ndarray] = {
        "auto_renew_off (involuntary_risk)": (test_df["latest_is_auto_renew"].to_numpy() == 0),
        "auto_renew_on": (test_df["latest_is_auto_renew"].to_numpy() == 1),
        "short_term_30d_plan": (test_df["latest_plan_is_short_term"].to_numpy() == 1),
        "long_term_180d_plan": (test_df["latest_plan_is_short_term"].to_numpy() == 0),
        "velocity_drop (<0.35)": (test_df["usage_velocity_7_30"].to_numpy() < 0.35),
    }

    results: Dict[str, Dict[str, Any]] = {}
    for name, mask in slices.items():
        if mask.sum() < 20 or y_true[mask].sum() < 5:
            continue
        results[name] = {
            "count": int(mask.sum()),
            "churn_rate": round(float(y_true[mask].mean()), 4),
            "pr_auc": round(float(average_precision_score(y_true[mask], y_prob[mask])), 4),
            "brier_score": round(float(brier_score_loss(y_true[mask], y_prob[mask])), 4),
        }
    return results


def save_evaluation_plots(
    y_true: np.ndarray,
    base_probs: np.ndarray,
    raw_lgb_probs: np.ndarray,
    cal_lgb_probs: np.ndarray,
    cost_curve: Dict[str, Any],
    plots_dir: Path,
) -> None:
    """Generate PR curve, reliability diagram, and Cost-Utility profit curve."""
    plots_dir.mkdir(parents=True, exist_ok=True)

    # 1. Precision-Recall Curve
    p_base, r_base, _ = precision_recall_curve(y_true, base_probs)
    p_champ, r_champ, _ = precision_recall_curve(y_true, cal_lgb_probs)
    plt.figure(figsize=(8, 5))
    plt.plot(r_base, p_base, linestyle="--", label=f"Baseline LogReg (PR-AUC={average_precision_score(y_true, base_probs):.3f})")
    plt.plot(r_champ, p_champ, linewidth=2.2, label=f"Calibrated LightGBM GOSS (PR-AUC={average_precision_score(y_true, cal_lgb_probs):.3f})")
    plt.axhline(y=float(y_true.mean()), color="gray", linestyle=":", label=f"No-Skill Baseline ({y_true.mean():.3f})")
    plt.xlabel("Recall")
    plt.ylabel("Precision")
    plt.title("Out-of-Time Precision-Recall Curve (OOT Test Cohort)")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(plots_dir / "pr_curve_comparison.png", dpi=180)
    plt.close()

    # 2. Calibration Reliability Diagram
    frac_raw, mean_raw = calibration_curve(y_true, raw_lgb_probs, n_bins=10, strategy="uniform")
    frac_cal, mean_cal = calibration_curve(y_true, cal_lgb_probs, n_bins=10, strategy="uniform")
    plt.figure(figsize=(7, 5))
    plt.plot([0, 1], [0, 1], "k--", label="Perfect Calibration")
    plt.plot(mean_raw, frac_raw, "o-", label=f"Raw LightGBM (Brier={brier_score_loss(y_true, raw_lgb_probs):.4f})")
    plt.plot(mean_cal, frac_cal, "s-", label=f"Isotonic Calibrated (Brier={brier_score_loss(y_true, cal_lgb_probs):.4f})")
    plt.xlabel("Mean Predicted Probability")
    plt.ylabel("Empirical Churn Fraction")
    plt.title("Probability Calibration Reliability Curve")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(plots_dir / "calibration_reliability_curve.png", dpi=180)
    plt.close()

    # 3. Cost-Utility Threshold Curve
    plt.figure(figsize=(8, 5))
    plt.plot(cost_curve["thresholds"], cost_curve["profits"], linewidth=2.2, color="#007acc")
    t_star = cost_curve["optimal_threshold_t_star"]
    max_p = cost_curve["max_net_retained_profit"]
    plt.axvline(x=t_star, color="red", linestyle="--", label=f"Optimal Threshold T* = {t_star:.2f} (Net=${max_p:,.0f})")
    plt.axvline(x=0.50, color="gray", linestyle=":", label=f"Default T = 0.50 (Net=${cost_curve['profit_at_default_0_50']:,.0f})")
    plt.xlabel("Decision Threshold (T)")
    plt.ylabel("Net Retained Revenue ($)")
    plt.title("Cost-Utility Decision Threshold Optimization")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(plots_dir / "cost_utility_threshold_curve.png", dpi=180)
    plt.close()


def run_evaluation() -> Dict[str, Any]:
    """Execute Phase 3 Out-of-Time evaluation, calibration audit, and T* tuning."""
    config = load_config()
    processed_dir = Path(config["paths"]["processed_data_dir"])
    models_dir = Path(config["paths"]["models_dir"])
    benchmarks_dir = Path(config["paths"]["benchmarks_dir"])

    with open(models_dir / "model_metadata.json", "r", encoding="utf-8") as f:
        metadata = json.load(f)
    feature_cols = metadata["feature_names"]

    test_df = pl.read_parquet(processed_dir / "test_features.parquet")
    X_test = test_df.select(feature_cols).to_numpy().astype(np.float64)
    y_test = test_df["is_churn"].to_numpy().astype(np.int32)

    baseline_model = joblib.load(models_dir / "baseline_logreg.joblib")
    champion_model = joblib.load(models_dir / "champion_lgbm.joblib")
    calibrator = joblib.load(models_dir / "isotonic_calibrator.joblib")

    base_probs = baseline_model.predict_proba(X_test)[:, 1]
    raw_lgb_probs = champion_model.predict_proba(X_test)[:, 1]
    cal_lgb_probs = calibrator.predict(raw_lgb_probs)

    # Metrics
    base_pr_auc = float(average_precision_score(y_test, base_probs))
    raw_pr_auc = float(average_precision_score(y_test, raw_lgb_probs))
    cal_pr_auc = float(average_precision_score(y_test, cal_lgb_probs))
    ci_low, ci_high = bootstrap_pr_auc_ci(y_test, cal_lgb_probs, seed=config["system"]["random_seed"])

    base_brier = float(brier_score_loss(y_test, base_probs))
    raw_brier = float(brier_score_loss(y_test, raw_lgb_probs))
    cal_brier = float(brier_score_loss(y_test, cal_lgb_probs))

    # Cost-Utility Optimization
    biz = config["business_utility"]
    cost_curve = optimize_cost_utility_threshold(
        y_true=y_test,
        y_prob=cal_lgb_probs,
        clv=float(biz["estimated_clv"]),
        retention_rate=float(biz["retention_success_rate"]),
        offer_cost=float(biz["retention_offer_cost"]),
    )

    slice_metrics = compute_slice_metrics(test_df, y_test, cal_lgb_probs)
    save_evaluation_plots(
        y_true=y_test,
        base_probs=base_probs,
        raw_lgb_probs=raw_lgb_probs,
        cal_lgb_probs=cal_lgb_probs,
        cost_curve=cost_curve,
        plots_dir=benchmarks_dir / "plots",
    )

    # Persist optimal threshold T* back into model metadata for serving
    metadata["optimal_threshold_t_star"] = cost_curve["optimal_threshold_t_star"]
    metadata["oot_pr_auc"] = round(cal_pr_auc, 4)
    metadata["oot_brier_score"] = round(cal_brier, 4)
    with open(models_dir / "model_metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    eval_report = {
        "evaluation_phase": "Phase 3: Out-of-Time Evaluation & Cost-Utility Optimization",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "oot_test_rows": int(len(y_test)),
        "oot_churn_prevalence": round(float(y_test.mean()), 4),
        "baseline_logistic_regression": {
            "pr_auc": round(base_pr_auc, 4),
            "roc_auc": round(float(roc_auc_score(y_test, base_probs)), 4),
            "brier_score": round(base_brier, 4),
        },
        "raw_lightgbm_goss": {
            "pr_auc": round(raw_pr_auc, 4),
            "roc_auc": round(float(roc_auc_score(y_test, raw_lgb_probs)), 4),
            "brier_score": round(raw_brier, 4),
        },
        "calibrated_lightgbm_goss": {
            "pr_auc": round(cal_pr_auc, 4),
            "pr_auc_95_ci": [ci_low, ci_high],
            "roc_auc": round(float(roc_auc_score(y_test, cal_lgb_probs)), 4),
            "brier_score": round(cal_brier, 4),
            "brier_reduction_pct": round(((raw_brier - cal_brier) / max(1e-9, raw_brier)) * 100, 2),
        },
        "cost_utility_optimization": {
            k: v for k, v in cost_curve.items() if k not in {"thresholds", "profits"}
        },
        "slice_error_analysis": slice_metrics,
    }

    with open(benchmarks_dir / "evaluation_metrics.json", "w", encoding="utf-8") as f:
        json.dump(eval_report, f, indent=2)

    logger.info(
        "OOT Evaluation -> Baseline PR-AUC=%.4f | Calibrated LightGBM PR-AUC=%.4f (95%% CI: [%.4f, %.4f]) | Brier: %.4f -> %.4f | T*=%.2f (Lift=$%.2f)",
        base_pr_auc,
        cal_pr_auc,
        ci_low,
        ci_high,
        raw_brier,
        cal_brier,
        cost_curve["optimal_threshold_t_star"],
        cost_curve["profit_lift_vs_default_0_50"],
    )
    return eval_report


if __name__ == "__main__":
    run_evaluation()
