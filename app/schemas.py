"""Pydantic v2 strict request and response schemas for the CVM FastAPI microservice."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class SubscriberFeaturesRequest(BaseModel):
    """Strict input payload representing a subscriber's current CVM feature vector."""

    model_config = ConfigDict(extra="ignore")

    customer_id: str = Field(..., examples=["VOIS_0049281"])
    city: int = Field(1, ge=0)
    city_freq: float = Field(0.4, ge=0.0, le=1.0)
    registered_via: int = Field(4, ge=0)
    gender_encoded: int = Field(1, ge=0, le=2)
    age_imputed: float = Field(32.0, ge=14.0, le=85.0)
    is_age_outlier: int = Field(0, ge=0, le=1)
    tenure_days: int = Field(420, ge=0)
    tx_frequency: int = Field(3, ge=0)
    tx_monetary_total: float = Field(447.0, ge=0.0)
    tx_arpu_mean: float = Field(149.0, ge=0.0)
    tx_discount_elasticity_mean: float = Field(0.0, ge=0.0, le=1.0)
    auto_renew_ratio: float = Field(0.5, ge=0.0, le=1.0)
    latest_is_auto_renew: int = Field(0, ge=0, le=1)
    auto_renew_volatility: int = Field(1, ge=0)
    has_previously_cancelled: int = Field(0, ge=0, le=1)
    latest_plan_is_short_term: int = Field(1, ge=0, le=1)
    days_since_last_tx: int = Field(14, ge=0)
    days_until_expiration: int = Field(6)
    mean_daily_secs_30d: float = Field(2400.0, ge=0.0)
    mean_daily_secs_7d: float = Field(320.0, ge=0.0)
    usage_velocity_7_30: float = Field(0.133, ge=0.0)
    active_days_30d: int = Field(12, ge=0, le=31)
    inactivity_days_30d: int = Field(18, ge=0, le=31)
    completion_ratio_30d: float = Field(0.65, ge=0.0)
    diversity_ratio_30d: float = Field(0.45, ge=0.0)
    proxy_tnps_score: Optional[float] = Field(None, ge=0.0, le=10.0)


class RiskFactor(BaseModel):
    """Single local TreeSHAP attribution driver."""

    feature: str
    value: float
    shap_value: float


class PredictResponse(BaseModel):
    """Real-time calibrated churn score, TreeSHAP drivers, and Next-Best-Action."""

    customer_id: str
    churn_probability: float
    is_churn_flag: bool
    optimal_threshold_t_star: float
    risk_tier: str
    clv_tier: str
    nps_segment: str
    recommended_action: str
    business_rationale: str
    top_risk_factors: List[RiskFactor]
    inference_latency_ms: float


class ExplainResponse(BaseModel):
    """Detailed local TreeSHAP positive and negative attribution breakdown."""

    customer_id: str
    churn_probability: float
    top_positive_drivers: List[RiskFactor]
    top_negative_drivers: List[RiskFactor]
    inference_latency_ms: float


class HealthResponse(BaseModel):
    """Service health, model readiness, and memory telemetry."""

    status: str
    model_version: str
    optimal_threshold_t_star: float
    cached_subscribers: int
    uptime_seconds: float
