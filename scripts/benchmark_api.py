"""Benchmark FastAPI inference & TreeSHAP latency against the sub-45ms P95 SLA."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient

from app.main import app


def run_api_latency_benchmark(n_requests: int = 250) -> dict:
    """Measure P50/P90/P95/P99 latency across /v1/predict and /v1/predict/{customer_id}."""
    payload = {
        "customer_id": "VOIS_0049281",
        "city": 1,
        "city_freq": 0.40,
        "registered_via": 4,
        "gender_encoded": 1,
        "age_imputed": 29.0,
        "is_age_outlier": 0,
        "tenure_days": 180,
        "tx_frequency": 2,
        "tx_monetary_total": 298.0,
        "tx_arpu_mean": 149.0,
        "tx_discount_elasticity_mean": 0.20,
        "auto_renew_ratio": 0.5,
        "latest_is_auto_renew": 0,
        "auto_renew_volatility": 1,
        "has_previously_cancelled": 1,
        "latest_plan_is_short_term": 1,
        "days_since_last_tx": 15,
        "days_until_expiration": 4,
        "mean_daily_secs_30d": 2400.0,
        "mean_daily_secs_7d": 210.0,
        "usage_velocity_7_30": 0.0875,
        "active_days_30d": 10,
        "inactivity_days_30d": 20,
        "completion_ratio_30d": 0.45,
        "diversity_ratio_30d": 0.30,
    }

    with TestClient(app) as client:
        # Warmup
        for _ in range(10):
            client.post("/v1/predict", json=payload)

        post_latencies = []
        for _ in range(n_requests):
            t0 = time.perf_counter()
            res = client.post("/v1/predict", json=payload)
            assert res.status_code == 200
            post_latencies.append((time.perf_counter() - t0) * 1000.0)

        # Cached O(1) lookup benchmark
        cached_id = next(iter(app.state._state.get("dummy", [])), None)
        # Fetch one cached ID directly from registry
        from app.main import registry
        sample_id = next(iter(registry.feature_cache.keys()))
        cached_latencies = []
        for _ in range(n_requests):
            t0 = time.perf_counter()
            res = client.get(f"/v1/predict/{sample_id}")
            assert res.status_code == 200
            cached_latencies.append((time.perf_counter() - t0) * 1000.0)

    report = {
        "benchmark_phase": "Phase 5: FastAPI Serving & TreeSHAP Latency SLA",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "requests_per_endpoint": n_requests,
        "sla_target_p95_ms": 45.0,
        "post_predict_payload": {
            "p50_ms": round(float(np.percentile(post_latencies, 50)), 3),
            "p90_ms": round(float(np.percentile(post_latencies, 90)), 3),
            "p95_ms": round(float(np.percentile(post_latencies, 95)), 3),
            "p99_ms": round(float(np.percentile(post_latencies, 99)), 3),
            "sla_met": bool(np.percentile(post_latencies, 95) < 45.0),
        },
        "get_predict_cached_customer": {
            "p50_ms": round(float(np.percentile(cached_latencies, 50)), 3),
            "p90_ms": round(float(np.percentile(cached_latencies, 90)), 3),
            "p95_ms": round(float(np.percentile(cached_latencies, 95)), 3),
            "p99_ms": round(float(np.percentile(cached_latencies, 99)), 3),
            "sla_met": bool(np.percentile(cached_latencies, 95) < 45.0),
        },
    }

    out_path = Path("benchmarks/api_latency_benchmark.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    run_api_latency_benchmark()
