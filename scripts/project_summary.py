"""CLI Executive Project Summary for Enterprise Telecom CVM & NBA Engine.

Usage:
    python scripts/project_summary.py
    python scripts/project_summary.py --json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.summary import load_project_summary  # noqa: E402


def render_cli_summary() -> None:
    """Print a structured, interview-ready project summary to stdout."""
    data = load_project_summary()
    proj = data["project"]
    dp = data["data_pipeline"]
    fe = data["feature_engineering"]
    pvp = data["polars_vs_pandas"]
    tr = data["training"]
    ev = data["evaluation"]
    tab = data["temporal_ablation"]
    sh = data["shap"]
    api = data["api_latency"]
    dr = data["drift_monitoring"]

    bar = "=" * 78
    sub = "-" * 78

    print(bar)
    print(f" ENTERPRISE TELECOM CVM RETENTION & NBA ENGINE (v{proj.get('version', '1.0.0')})")
    print(f" HF Dataset: {proj.get('huggingface_repo', 'N/A')} | Architecture: Polars + LightGBM GOSS + TreeSHAP + FastAPI")
    print(bar)

    print("\n[1] SCALE & DATA ENGINEERING (Polars Lazy Streaming + Parquet)")
    print(sub)
    if dp:
        print(
            f"  KKBox Full Scale : {dp.get('total_transactions_processed', 0):,} transactions | "
            f"{dp.get('total_user_logs_processed', 0):,} logs | {dp.get('total_subscribers_processed', 0):,} subscribers"
        )
        print(
            f"  Cohort Split     : Train={dp.get('train_rows', 0):,} | Val={dp.get('val_rows', 0):,} | "
            f"Holdout={dp.get('oot_test_rows', 0):,} (Cutoff <= {dp.get('train_cutoff_applied', 'N/A')}) in {dp.get('execution_time_seconds', 0)}s"
        )
    if fe:
        print(
            f"  Full Feature Eng : {fe.get('total_features', 26)} features across 970,960 subscribers in "
            f"{fe.get('execution_time_seconds', 0)}s (Train median age={fe.get('fitted_train_median_age', 'N/A')})"
        )
    if pvp:
        print(
            f"  50K Polars Speed : {pvp.get('pandas_eager_seconds')}s (Pandas) -> {pvp.get('polars_streaming_seconds')}s (Polars) "
            f"[{pvp.get('speedup_multiplier')}x faster | -{pvp.get('latency_reduction_pct')}% latency | "
            f"Py Heap {pvp.get('pandas_py_tracemalloc_mb')}MB -> {pvp.get('polars_py_tracemalloc_mb')}MB]"
        )

    print("\n[2] MODELING, ISOTONIC CALIBRATION & COST-UTILITY ECONOMICS")
    print(sub)
    if ev:
        lr = ev.get("baseline_logistic_regression", {})
        raw = ev.get("raw_lightgbm_goss", {})
        cal = ev.get("calibrated_lightgbm_goss", {})
        cu = ev.get("cost_utility_optimization", {})
        print(
            f"  Holdout Cohort   : {ev.get('oot_test_rows', 0):,} unseen rows | "
            f"Churn Rate={ev.get('oot_churn_prevalence', 0)*100:.2f}% | scale_pos_weight={tr.get('scale_pos_weight', 'N/A')}"
        )
        print(f"  Baseline LogReg  : PR-AUC={lr.get('pr_auc')} | ROC-AUC={lr.get('roc_auc')} | Brier={lr.get('brier_score')}")
        print(f"  Raw LightGBM GOSS: PR-AUC={raw.get('pr_auc')} | ROC-AUC={raw.get('roc_auc')} | Brier={raw.get('brier_score')}")
        print(
            f"  Calibrated LGBM  : PR-AUC={cal.get('pr_auc')} (95% CI {cal.get('pr_auc_95_ci')}) | "
            f"ROC-AUC={cal.get('roc_auc')} | Brier={cal.get('brier_score')} (-{cal.get('brier_reduction_pct')}% error)"
        )
        blanket = cu.get("profit_treat_everyone", 0)
        blanket_str = f"-${abs(blanket):,.2f}" if blanket < 0 else f"${blanket:,.2f}"
        print(
            f"  Cost-Utility T*  : T*={cu.get('optimal_threshold_t_star')} | Max Net Profit=${cu.get('max_net_retained_profit', 0):,.2f} "
            f"| Lift vs 0.50=+${cu.get('profit_lift_vs_default_0_50', 0):,.2f} | Blanket Offer Loss={blanket_str}"
        )

    print("\n[3] TEMPORAL LEAKAGE & CUTOFF ABLATION (970,960 KKBox Cohort)")
    print(sub)
    for reg in tab.get("regimes", []):
        print(
            f"  {reg['regime']:42s} | tx<={reg['transaction_cutoff']} logs<={reg['logs_cutoff']} | "
            f"PR-AUC={reg['calibrated_pr_auc']:.4f} | ROC={reg['calibrated_roc_auc']:.4f} | T*={reg['optimal_threshold_t_star']}"
        )

    print("\n[4] EXPLAINABILITY (TreeSHAP), SERVING SLA & DRIFT MONITORING")
    print(sub)
    if sh:
        top3 = ", ".join(f"{d['feature']} ({d['mean_abs_shap']})" for d in sh.get("top_10_global_drivers", [])[:4])
        print(
            f"  TreeSHAP Latency : P50={sh.get('single_request_shap_p50_ms')}ms | P95={sh.get('single_request_shap_p95_ms')}ms | "
            f"Top Drivers: {top3}"
        )
    if api:
        post = api.get("post_predict_payload", {})
        get_c = api.get("get_predict_cached_customer", {})
        print(
            f"  FastAPI SLA (<45): POST /v1/predict P50={post.get('p50_ms')}ms P95={post.get('p95_ms')}ms | "
            f"GET cached P50={get_c.get('p50_ms')}ms P95={get_c.get('p95_ms')}ms"
        )
    if dr:
        alerts = ", ".join(dr.get("drift_alerts", [])) or "None"
        print(
            f"  PSI Drift Audit  : {dr.get('features_checked')} features checked | "
            f"Alerts={dr.get('drift_alerts_count')} ({alerts}; tenure_days PSI={dr.get('feature_psi_breakdown', {}).get('tenure_days', {}).get('psi', 'N/A')})"
        )

    print("\n[5] LIVE INTERFACES & ARTIFACTS")
    print(sub)
    print("  Web Demo UI      : http://127.0.0.1:8000/  (or /demo)")
    print("  Swagger API Docs : http://127.0.0.1:8000/docs")
    print("  Architecture File: architecture.excalidraw (open in https://excalidraw.com or VS Code Excalidraw extension)")
    print(f"  Diagnostic Plots : {', '.join(data.get('available_plots', []))}")
    print(bar)


def main() -> None:
    parser = argparse.ArgumentParser(description="Display Telecom CVM executive project summary.")
    parser.add_argument("--json", action="store_true", help="Emit raw JSON summary payload.")
    args = parser.parse_args()

    if args.json:
        print(json.dumps(load_project_summary(), indent=2))
    else:
        render_cli_summary()


if __name__ == "__main__":
    main()
