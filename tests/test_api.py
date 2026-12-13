"""FastAPI contract, schema validation, and P95 latency SLA tests."""

import time

import numpy as np
from fastapi.testclient import TestClient

from app.main import app


def test_health_and_predict_contract_and_latency() -> None:
    """Verify /health, /v1/predict, /v1/explain, cached lookup, and sub-45ms P95 SLA."""
    with TestClient(app) as client:
        # 1. Interactive Demo Cockpit UI, Summary, Plots & Samples
        demo = client.get("/")
        assert demo.status_code == 200
        assert "Enterprise Telecom CVM" in demo.text
        assert "Live Architecture Flow Visualizer" in demo.text

        summary_res = client.get("/v1/demo/summary")
        assert summary_res.status_code == 200
        s_data = summary_res.json()
        assert s_data["evaluation"]["calibrated_lightgbm_goss"]["pr_auc"] > 0.9
        assert len(s_data["available_plots"]) == 4

        plot_res = client.get("/benchmarks/plots/pr_curve_comparison.png")
        assert plot_res.status_code == 200

        samples_res = client.get("/v1/demo/samples")
        assert samples_res.status_code == 200
        samples = samples_res.json()["samples"]
        assert len(samples) > 0

        # Ensure every real cached sample passes /v1/predict schema validation
        for sample in samples:
            sample_payload = {"customer_id": sample["customer_id"], **sample["features"]}
            res = client.post("/v1/predict", json=sample_payload)
            assert res.status_code == 200

        # 2. Health check
        health = client.get("/health")
        assert health.status_code == 200
        h_data = health.json()
        assert h_data["status"] == "healthy"
        assert h_data["cached_subscribers"] > 0

        # 2. Full payload prediction + NBA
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
        pred = client.post("/v1/predict", json=payload)
        assert pred.status_code == 200
        p_data = pred.json()
        assert 0.0 <= p_data["churn_probability"] <= 1.0
        assert p_data["recommended_action"].startswith("ACTION_")
        assert len(p_data["top_risk_factors"]) == 3

        # 3. Explain endpoint
        exp = client.post("/v1/explain", json=payload)
        assert exp.status_code == 200
        assert "top_positive_drivers" in exp.json()

        # 4. In-memory O(1) lookup + P95 latency SLA check (<45ms)
        latencies_ms = []
        for _ in range(50):
            t0 = time.perf_counter()
            res = client.post("/v1/predict", json=payload)
            assert res.status_code == 200
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)

        p95_ms = float(np.percentile(latencies_ms, 95))
        assert p95_ms < 45.0, f"P95 latency {p95_ms:.2f}ms exceeded 45ms SLA!"
