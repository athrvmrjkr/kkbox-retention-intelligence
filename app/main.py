"""Asynchronous FastAPI Microservice for Telecom CVM Scoring & Next-Best-Action.

Architecture highlights for sub-45ms P95 latency SLA:
    1. Model, Isotonic calibrator, TreeSHAP explainer, and Parquet subscriber lookup
       cache are pre-loaded into RAM during FastAPI `lifespan` startup (zero disk I/O).
    2. CPU-bound LightGBM + TreeSHAP scoring is offloaded via `run_in_threadpool`
       so the asyncio event loop never blocks under concurrent load.
    3. `ORJSONResponse` provides native C-speed JSON serialization.

Acronyms:
    CVM: Customer Value Management
    NBA: Next-Best-Action
    SLA: Service Level Agreement
    RAM: Random Access Memory
"""

from __future__ import annotations

import json
import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List

os.environ.setdefault("LOKY_MAX_CPU_COUNT", str(os.cpu_count() or 4))

import joblib
import numpy as np
import polars as pl
from fastapi import FastAPI, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.demo_ui import DEMO_HTML
from app.schemas import (
    ExplainResponse,
    HealthResponse,
    PredictResponse,
    RiskFactor,
    SubscriberFeaturesRequest,
)
from src.explain import ChurnTreeExplainer
from src.feature_engineering import load_config
from src.nba_engine import recommend_next_best_action
from src.summary import load_project_summary

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("CVM.ServingAPI")


class ModelRegistry:
    """In-memory singleton holding pre-warmed ML models, SHAP explainer, and feature cache."""

    def __init__(self) -> None:
        self.champion_model: Any = None
        self.calibrator: Any = None
        self.explainer: ChurnTreeExplainer | None = None
        self.feature_names: List[str] = []
        self.optimal_threshold: float = 0.35
        self.model_version: str = "1.0.0"
        self.feature_cache: Dict[str, np.ndarray] = {}
        self.startup_time: float = time.perf_counter()

    def load_artifacts(self, config_path: str = "configs/config.yaml") -> None:
        """Load models and Parquet feature store into RAM at server startup."""
        config = load_config(config_path)
        models_dir = Path(config["paths"]["models_dir"])
        processed_dir = Path(config["paths"]["processed_data_dir"])

        with open(models_dir / "model_metadata.json", "r", encoding="utf-8") as f:
            metadata = json.load(f)

        self.feature_names = metadata["feature_names"]
        self.optimal_threshold = float(metadata.get("optimal_threshold_t_star", 0.35))
        self.model_version = str(metadata.get("model_version", config["system"]["version"]))

        self.champion_model = joblib.load(models_dir / "champion_lgbm.joblib")
        self.calibrator = joblib.load(models_dir / "isotonic_calibrator.joblib")
        self.explainer = ChurnTreeExplainer(self.champion_model, self.feature_names)

        # Warm in-memory Parquet lookup cache for O(1) customer_id scoring
        cache_file = processed_dir / "test_features.parquet"
        if not cache_file.exists():
            cache_file = processed_dir / "train_features.parquet"

        if cache_file.exists():
            df = pl.scan_parquet(cache_file).select(["msno", *self.feature_names]).head(50000).collect()
            msnos = df["msno"].to_list()
            vectors = df.select(self.feature_names).to_numpy().astype(np.float64)
            self.feature_cache = {m: vectors[i] for i, m in enumerate(msnos)}
            logger.info("Warmed in-memory feature cache with %d subscribers from %s", len(self.feature_cache), cache_file)

        self.startup_time = time.perf_counter()
        logger.info("FastAPI ModelRegistry pre-warmed (version=%s, T*=%.2f).", self.model_version, self.optimal_threshold)


registry = ModelRegistry()


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize models into RAM on startup; release cleanly on shutdown."""
    registry.load_artifacts()
    yield
    registry.feature_cache.clear()


app = FastAPI(
    title="Enterprise Telecom CVM Churn & Next-Best-Action API",
    version="1.0.0",
    lifespan=lifespan,
)

plots_dir = Path("benchmarks/plots")
if plots_dir.exists():
    app.mount("/benchmarks/plots", StaticFiles(directory=str(plots_dir)), name="benchmark_plots")


def _compute_proxy_tnps(payload_dict: Dict[str, Any]) -> float:
    """Derive Proxy tNPS if omitted in real-time request."""
    if payload_dict.get("proxy_tnps_score") is not None:
        return float(payload_dict["proxy_tnps_score"])
    score = 8.0
    if payload_dict.get("latest_is_auto_renew", 1) == 0:
        score -= 2.5
    if payload_dict.get("active_days_30d", 0) > 0 and payload_dict.get("usage_velocity_7_30", 1.0) < 0.35:
        score -= 3.0
    if payload_dict.get("has_previously_cancelled", 0) == 1:
        score -= 3.5
    if payload_dict.get("tenure_days", 0) > 730:
        score += 1.0
    if payload_dict.get("completion_ratio_30d", 0.0) > 0.75:
        score += 1.0
    return float(np.clip(score, 0.0, 10.0))


def _score_vector_sync(customer_id: str, feature_vector: np.ndarray, features_dict: Dict[str, float]) -> PredictResponse:
    """Synchronous CPU-bound inference + TreeSHAP + NBA executed in AnyIO threadpool."""
    t0 = time.perf_counter()
    row = feature_vector.reshape(1, -1)

    raw_prob = float(registry.champion_model.predict_proba(row)[0, 1])
    calibrated_prob = float(registry.calibrator.predict([raw_prob])[0])

    top_factors = registry.explainer.explain_instance(row, top_k=3)
    nba = recommend_next_best_action(
        churn_probability=calibrated_prob,
        features=features_dict,
        top_risk_factors=top_factors,
        optimal_threshold=registry.optimal_threshold,
    )

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return PredictResponse(
        customer_id=customer_id,
        churn_probability=round(calibrated_prob, 4),
        is_churn_flag=calibrated_prob >= registry.optimal_threshold,
        optimal_threshold_t_star=registry.optimal_threshold,
        risk_tier=nba.risk_tier,
        clv_tier=nba.clv_tier,
        nps_segment=nba.nps_segment,
        recommended_action=nba.recommended_action,
        business_rationale=nba.business_rationale,
        top_risk_factors=[RiskFactor(**f) for f in top_factors],
        inference_latency_ms=latency_ms,
    )


def _explain_vector_sync(customer_id: str, feature_vector: np.ndarray) -> ExplainResponse:
    """Compute top positive & negative TreeSHAP drivers in threadpool."""
    t0 = time.perf_counter()
    row = feature_vector.reshape(1, -1)
    raw_prob = float(registry.champion_model.predict_proba(row)[0, 1])
    calibrated_prob = float(registry.calibrator.predict([raw_prob])[0])

    all_factors = registry.explainer.explain_instance(row, top_k=len(registry.feature_names))
    pos_drivers = [RiskFactor(**f) for f in all_factors if f["shap_value"] > 0][:5]
    neg_drivers = [RiskFactor(**f) for f in all_factors if f["shap_value"] < 0][:5]

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    return ExplainResponse(
        customer_id=customer_id,
        churn_probability=round(calibrated_prob, 4),
        top_positive_drivers=pos_drivers,
        top_negative_drivers=neg_drivers,
        inference_latency_ms=latency_ms,
    )


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
@app.get("/demo", response_class=HTMLResponse, include_in_schema=False)
async def demo_cockpit() -> HTMLResponse:
    """Serve interactive Telecom CVM live demo cockpit UI."""
    return HTMLResponse(content=DEMO_HTML)


@app.get("/v1/demo/samples", include_in_schema=False)
async def demo_samples() -> Dict[str, Any]:
    """Return diverse cached KKBox holdout subscribers for live cockpit demos."""
    samples: List[Dict[str, Any]] = []
    if not registry.feature_cache:
        return {"samples": samples}

    idx_arpu = registry.feature_names.index("tx_arpu_mean")
    idx_exp = registry.feature_names.index("days_until_expiration")
    idx_auto = registry.feature_names.index("latest_is_auto_renew")

    items = list(registry.feature_cache.items())[:250]
    batch_X = np.vstack([vec for _, vec in items])
    raw_probs = registry.champion_model.predict_proba(batch_X)[:, 1]
    cal_probs = registry.calibrator.predict(raw_probs)

    flagged: List[Dict[str, Any]] = []
    retained: List[Dict[str, Any]] = []

    for (cid, vec), prob_val in zip(items, cal_probs):
        prob = float(prob_val)
        entry = {
            "customer_id": cid,
            "churn_probability": round(prob, 4),
            "label": (
                f"{cid[:12]}... | Prob {prob*100:.1f}% | "
                f"ARPU ${vec[idx_arpu]:.0f} | Exp {vec[idx_exp]:.0f}d | Auto={int(vec[idx_auto])}"
            ),
            "features": {name: float(vec[i]) for i, name in enumerate(registry.feature_names)},
        }
        if prob >= registry.optimal_threshold and len(flagged) < 4:
            flagged.append(entry)
        elif prob < registry.optimal_threshold and len(retained) < 4:
            retained.append(entry)
        if len(flagged) >= 4 and len(retained) >= 4:
            break

    return {"samples": flagged + retained}


@app.get("/v1/demo/summary", include_in_schema=False)
async def demo_summary() -> Dict[str, Any]:
    """Return full verified evaluation benchmarks and project summary telemetry."""
    return load_project_summary()


@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Return service health, loaded model version, and cache size."""
    if registry.champion_model is None:
        raise HTTPException(status_code=503, detail="Models not loaded")
    return HealthResponse(
        status="healthy",
        model_version=registry.model_version,
        optimal_threshold_t_star=registry.optimal_threshold,
        cached_subscribers=len(registry.feature_cache),
        uptime_seconds=round(time.perf_counter() - registry.startup_time, 2),
    )


@app.post("/v1/predict", response_model=PredictResponse)
async def predict_churn(payload: SubscriberFeaturesRequest) -> PredictResponse:
    """Score subscriber payload, explain via TreeSHAP, and prescribe NBA."""
    data = payload.model_dump()
    data["proxy_tnps_score"] = _compute_proxy_tnps(data)
    feature_vector = np.array([float(data[col]) for col in registry.feature_names], dtype=np.float64)
    return await run_in_threadpool(_score_vector_sync, payload.customer_id, feature_vector, data)


@app.get("/v1/predict/{customer_id:path}", response_model=PredictResponse)
async def predict_cached_customer(customer_id: str) -> PredictResponse:
    """O(1) instant scoring using pre-loaded in-memory Parquet subscriber cache."""
    vec = registry.feature_cache.get(customer_id)
    if vec is None:
        raise HTTPException(status_code=404, detail=f"Subscriber {customer_id} not found in feature cache")
    features_dict = {name: float(vec[idx]) for idx, name in enumerate(registry.feature_names)}
    return await run_in_threadpool(_score_vector_sync, customer_id, vec, features_dict)


@app.post("/v1/explain", response_model=ExplainResponse)
async def explain_churn(payload: SubscriberFeaturesRequest) -> ExplainResponse:
    """Return positive and negative local TreeSHAP feature attributions."""
    data = payload.model_dump()
    data["proxy_tnps_score"] = _compute_proxy_tnps(data)
    feature_vector = np.array([float(data[col]) for col in registry.feature_names], dtype=np.float64)
    return await run_in_threadpool(_explain_vector_sync, payload.customer_id, feature_vector)
