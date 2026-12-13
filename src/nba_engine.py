"""Enterprise Telecom CVM Next-Best-Action (NBA) Decision Engine.

Bridges predictive churn probabilities, TreeSHAP root-cause attributions,
Customer Lifetime Value (CLV) tiering, and Proxy tNPS sentiment into
prescriptive commercial retention/up-sell actions.

Golden Rule of Telecom CVM:
    Never trigger an up-sell promotion to a high-risk NPS Detractor.

Acronyms:
    NBA: Next-Best-Action
    CVM: Customer Value Management
    CLV: Customer Lifetime Value
    tNPS: Transactional Net Promoter Score
    SHAP: SHapley Additive exPlanations
    ARPU: Average Revenue Per User
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass(frozen=True)
class NBADecision:
    """Structured prescriptive retention/up-sell decision for a subscriber."""

    recommended_action: str
    risk_tier: str
    clv_tier: str
    nps_segment: str
    primary_driver: str
    business_rationale: str


BILLING_DRIVERS = {
    "latest_is_auto_renew",
    "auto_renew_ratio",
    "auto_renew_volatility",
    "tx_discount_elasticity_mean",
}

USAGE_DRIVERS = {
    "usage_velocity_7_30",
    "mean_daily_secs_7d",
    "mean_daily_secs_30d",
    "inactivity_days_30d",
    "active_days_30d",
}

CONTRACT_DRIVERS = {
    "has_previously_cancelled",
    "latest_plan_is_short_term",
    "days_until_expiration",
    "days_since_last_tx",
}


def classify_risk_tier(churn_probability: float, optimal_threshold: float = 0.35) -> str:
    """Map calibrated churn probability to business risk tier anchored on T*."""
    if churn_probability >= 0.65:
        return "HIGH"
    if churn_probability >= optimal_threshold:
        return "MEDIUM"
    return "LOW"


def classify_clv_tier(tx_arpu_mean: float, tx_monetary_total: float) -> str:
    """Segment subscriber value tier from historical ARPU and cumulative spend."""
    if tx_arpu_mean >= 180.0 or tx_monetary_total >= 450.0:
        return "HIGH"
    if tx_arpu_mean >= 120.0 or tx_monetary_total >= 250.0:
        return "MEDIUM"
    return "LOW"


def classify_nps_segment(proxy_tnps_score: float) -> str:
    """Convert numeric 0-10 Proxy tNPS score into Vodafone NPS segment."""
    if proxy_tnps_score <= 6.0:
        return "DETRACTOR"
    if proxy_tnps_score < 9.0:
        return "PASSIVE"
    return "PROMOTER"


def recommend_next_best_action(
    churn_probability: float,
    features: Dict[str, float],
    top_risk_factors: List[Dict[str, Any]],
    optimal_threshold: float = 0.35,
) -> NBADecision:
    """Determine the optimal prescriptive retention or up-sell action.

    Args:
        churn_probability: Calibrated 30-day churn probability in [0, 1].
        features: Subscriber feature dictionary (including ARPU, velocity, proxy_tnps).
        top_risk_factors: Sorted list of local TreeSHAP contributions (`feature`, `shap_value`).
        optimal_threshold: Cost-Utility threshold T*.

    Returns:
        NBADecision containing the exact action code and business rationale.
    """
    risk_tier = classify_risk_tier(churn_probability, optimal_threshold)
    clv_tier = classify_clv_tier(
        tx_arpu_mean=float(features.get("tx_arpu_mean", 149.0)),
        tx_monetary_total=float(features.get("tx_monetary_total", 298.0)),
    )
    nps_segment = classify_nps_segment(float(features.get("proxy_tnps_score", 7.0)))

    # Identify strongest positive SHAP risk contributor
    positive_drivers = [f["feature"] for f in top_risk_factors if f.get("shap_value", 0.0) > 0]
    primary_driver = positive_drivers[0] if positive_drivers else (
        top_risk_factors[0]["feature"] if top_risk_factors else "tenure_days"
    )

    # 1. High Churn Risk Policy Routing
    if risk_tier == "HIGH":
        if clv_tier == "LOW" and nps_segment != "DETRACTOR":
            return NBADecision(
                recommended_action="ACTION_AUTOMATED_APP_NOTIFICATION",
                risk_tier=risk_tier,
                clv_tier=clv_tier,
                nps_segment=nps_segment,
                primary_driver=primary_driver,
                business_rationale="High risk on low-CLV account: dispatch zero-marginal-cost in-app nudge to preserve EBITDA.",
            )

        if primary_driver in BILLING_DRIVERS or features.get("latest_is_auto_renew", 1) == 0:
            return NBADecision(
                recommended_action="ACTION_REVERT_AUTOPAY_CASHBACK",
                risk_tier=risk_tier,
                clv_tier=clv_tier,
                nps_segment=nps_segment,
                primary_driver=primary_driver,
                business_rationale="Involuntary/billing friction detected: trigger payment retry SMS + INR 50 cashback on UPI auto-pay setup.",
            )

        if primary_driver in USAGE_DRIVERS or features.get("usage_velocity_7_30", 1.0) < 0.35:
            return NBADecision(
                recommended_action="ACTION_SERVICE_RECOVERY_DATA_BOOSTER",
                risk_tier=risk_tier,
                clv_tier=clv_tier,
                nps_segment=nps_segment,
                primary_driver=primary_driver,
                business_rationale="Acute engagement drop on at-risk subscriber: dispatch complimentary 5GB high-speed booster + network quality check.",
            )

        return NBADecision(
            recommended_action="ACTION_PRIORITY_RETENTION_CALLBACK",
            risk_tier=risk_tier,
            clv_tier=clv_tier,
            nps_segment=nps_segment,
            primary_driver=primary_driver,
            business_rationale="High-risk Detractor/cancellation history: route to senior CVM care desk for service recovery & contract rescue.",
        )

    # 2. Medium Churn Risk Policy Routing
    if risk_tier == "MEDIUM":
        if features.get("latest_plan_is_short_term", 1) == 1 or primary_driver in CONTRACT_DRIVERS:
            return NBADecision(
                recommended_action="ACTION_LOCKIN_ANNUAL_DISCOUNT",
                risk_tier=risk_tier,
                clv_tier=clv_tier,
                nps_segment=nps_segment,
                primary_driver=primary_driver,
                business_rationale="Medium risk on short-term month-to-month plan: offer 20% discount to lock in 12-month renewal.",
            )
        return NBADecision(
            recommended_action="ACTION_PROACTIVE_LOYALTY_PERK",
            risk_tier=risk_tier,
            clv_tier=clv_tier,
            nps_segment=nps_segment,
            primary_driver=primary_driver,
            business_rationale="Moderate churn propensity: award loyalty OTT/partner perk to reinforce stickiness without margin-eroding cash discounts.",
        )

    # 3. Low Churn Risk Policy Routing (Never up-sell a Detractor!)
    if (
        nps_segment == "PROMOTER"
        and features.get("usage_velocity_7_30", 1.0) >= 0.85
        and clv_tier in {"HIGH", "MEDIUM"}
    ):
        return NBADecision(
            recommended_action="ACTION_UPSELL_FAMILY_BUNDLE",
            risk_tier=risk_tier,
            clv_tier=clv_tier,
            nps_segment=nps_segment,
            primary_driver=primary_driver,
            business_rationale="Healthy Promoter with strong engagement: eligible for convergence broadband/family bundle cross-sell to lift ARPU.",
        )

    return NBADecision(
        recommended_action="ACTION_NONE",
        risk_tier=risk_tier,
        clv_tier=clv_tier,
        nps_segment=nps_segment,
        primary_driver=primary_driver,
        business_rationale="Low churn risk and stable margin profile: suppress promotional spend to avoid unnecessary discount leakage.",
    )
