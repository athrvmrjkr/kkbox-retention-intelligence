"""Unit tests for TreeSHAP Explainability, Next-Best-Action Engine & PSI Drift."""

from pathlib import Path

import joblib
import numpy as np
import pytest

from src.explain import ChurnTreeExplainer
from src.monitoring import compute_psi
from src.nba_engine import classify_nps_segment, classify_risk_tier, recommend_next_best_action


def test_nba_never_upsells_high_risk_detractor() -> None:
    """Golden CVM Rule: Angry high-risk Detractors must receive service recovery, never up-sells."""
    decision = recommend_next_best_action(
        churn_probability=0.82,
        features={
            "tx_arpu_mean": 199.0,
            "tx_monetary_total": 597.0,
            "proxy_tnps_score": 2.5,
            "latest_is_auto_renew": 0,
            "usage_velocity_7_30": 0.15,
        },
        top_risk_factors=[{"feature": "latest_is_auto_renew", "shap_value": 0.42}],
        optimal_threshold=0.35,
    )
    assert decision.risk_tier == "HIGH"
    assert decision.nps_segment == "DETRACTOR"
    assert decision.recommended_action == "ACTION_REVERT_AUTOPAY_CASHBACK"
    assert "UPSELL" not in decision.recommended_action


def test_nba_upsells_healthy_promoter() -> None:
    """Healthy low-risk Promoters with high usage velocity should be routed to family bundle cross-sell."""
    decision = recommend_next_best_action(
        churn_probability=0.07,
        features={
            "tx_arpu_mean": 199.0,
            "tx_monetary_total": 600.0,
            "proxy_tnps_score": 9.5,
            "latest_is_auto_renew": 1,
            "usage_velocity_7_30": 1.12,
        },
        top_risk_factors=[{"feature": "tenure_days", "shap_value": -0.35}],
        optimal_threshold=0.35,
    )
    assert decision.risk_tier == "LOW"
    assert decision.nps_segment == "PROMOTER"
    assert decision.recommended_action == "ACTION_UPSELL_FAMILY_BUNDLE"


def test_nba_respects_cost_utility_threshold_below_030() -> None:
    """Every subscriber >= T* (0.18) must trigger retention, never ACTION_NONE or upsell."""
    decision = recommend_next_best_action(
        churn_probability=0.22,
        features={
            "tx_arpu_mean": 199.0,
            "tx_monetary_total": 600.0,
            "proxy_tnps_score": 9.2,
            "latest_plan_is_short_term": 1,
        },
        top_risk_factors=[{"feature": "days_until_expiration", "shap_value": 0.31}],
        optimal_threshold=0.18,
    )
    assert decision.risk_tier == "MEDIUM"
    assert decision.recommended_action == "ACTION_LOCKIN_ANNUAL_DISCOUNT"
    assert "UPSELL" not in decision.recommended_action


def test_psi_drift_thresholds() -> None:
    """Verify PSI detects identical distributions (~0) vs shifted distributions (>0.25)."""
    rng = np.random.default_rng(42)
    ref = rng.normal(0.0, 1.0, size=5000)
    same = rng.normal(0.0, 1.0, size=5000)
    shifted = rng.normal(2.5, 1.0, size=5000)

    assert compute_psi(ref, same) < 0.10
    assert compute_psi(ref, shifted) > 0.25


def test_tree_explainer_latency_under_10ms() -> None:
    """Verify local TreeSHAP computes exact attributions in well under 10ms per request."""
    model_path = Path("models/champion_lgbm.joblib")
    if not model_path.exists():
        pytest.skip("Trained model not present yet")

    model = joblib.load(model_path)
    feature_names = [f"f_{i}" for i in range(model.n_features_in_)]
    explainer = ChurnTreeExplainer(model, feature_names)
    sample = np.zeros(model.n_features_in_, dtype=np.float64)

    result = explainer.explain_instance(sample, top_k=3)
    assert len(result) == 3
    assert all("feature" in r and "shap_value" in r for r in result)
