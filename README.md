# Enterprise Telecom CVM Retention Intelligence & Next-Best-Action (NBA) Engine

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Polars Streaming](https://img.shields.io/badge/data-Polars%20Streaming-orange.svg)](https://docs.pola.rs/)
[![Engine: LightGBM GOSS](https://img.shields.io/badge/algorithm-LightGBM%20GOSS-green.svg)](https://lightgbm.readthedocs.io/)
[![Explainability: TreeSHAP](https://img.shields.io/badge/XAI-TreeSHAP-red.svg)](https://shap.readthedocs.io/)
[![Framework: FastAPI](https://img.shields.io/badge/serving-FastAPI-009688.svg)](https://fastapi.tiangolo.com)
[![Tests: 13 Passed](https://img.shields.io/badge/tests-13%20passed-brightgreen.svg)](#verification--tests)

**Author:** Atharva Mirajkar (MSc Data Science, Fergusson College, Pune)  
**Target Domain:** Telecom Customer Value Management (CVM) Analytics (_VOIS) & Digital Subscription Retention  
**Dataset Cloud Hub:** [Hugging Face Datasets (`athrvmrjkr/telecom-cvm-kkbox`)](https://huggingface.co/athrvmrjkr)

---

## 1. Executive Summary & Business Impact

In subscription telecommunications, Customer Acquisition Cost (CAC) exceeds retention cost by **5x–7x**. Passive binary churn predictions fail in commercial operations because they neither quantify financial ROI nor tell customer-care agents *why* a subscriber is leaving or *what* offer to trigger.

This repository implements an end-to-end **Customer Value Management (CVM)** decision platform:
1. **Leakage-Free Out-of-Time (OOT) Validation:** Strict chronological cutoffs (`2017-02-28` train/val vs. `2017-03-31` unseen OOT test) prevent future billing events from leaking into historical training states.
2. **Polars Streaming Feature Store:** Vectorized lazy `scan_parquet` execution with column projection processes 50K-subscriber multi-table cohorts (26 features: RFM billing friction, 7d-vs-30d Usage Velocity, Proxy tNPS) in **0.49s** (`0.58s` end-to-end across train/val/OOT).
3. **Cost-Sensitive LightGBM GOSS + Isotonic Calibration:** Outperforms Logistic Regression on imbalanced (~11–13% churn) OOT evaluation (**0.7332 PR-AUC**, **0.9378 ROC-AUC**), while post-hoc Isotonic Regression slashes Brier calibration error by **30.88%** (`0.0874 → 0.0604`).
4. **Cost-Utility Threshold Optimization ($T^*$):** Sweeps thresholds against $\text{Net Profit}(T) = \text{TP}(T)\cdot(\text{CLV}\cdot r - C_{\text{offer}}) - \text{FP}(T)\cdot C_{\text{offer}}$ to isolate $T^* = 0.14$, generating **+$16,194 net retained profit lift** over a naive `0.50` threshold.
5. **TreeSHAP + Prescriptive NBA & Proxy tNPS Guardrails:** Sub-2ms local Shapley attributions route subscribers to targeted interventions (UPI auto-pay cashback, 5GB service recovery booster, 12-month lock-in discount, or convergence cross-sell) while ensuring high-risk Detractors never receive irritating up-sell offers.
6. **Sub-45ms Async FastAPI Serving & Drift Monitoring:** In-memory model/SHAP/Parquet caching + `run_in_threadpool` non-blocking inference delivers **7.71ms P95 latency** (`POST /v1/predict`) and **1.24ms P95 TreeSHAP**, packaged in a multi-stage non-root Docker container with automated **PSI (Population Stability Index)** drift checks.

---

## 2. Empirical Benchmark Summary

| Component / Model | Metric | Measured Result | Reference Artifact |
| :--- | :--- | :---: | :--- |
| **Feature Pipeline (Polars Streaming)** | 50K Cohort Compute | **0.486s** (26 features) | [feature_engineering_benchmark.json](benchmarks/feature_engineering_benchmark.json) |
| **Baseline: Logistic Regression (L2)** | OOT PR-AUC / Brier | 0.7228 / 0.1099 | [evaluation_metrics.json](benchmarks/evaluation_metrics.json) |
| **Champion: Raw LightGBM (GOSS)** | OOT PR-AUC / Brier | 0.7492 / 0.0874 | [evaluation_metrics.json](benchmarks/evaluation_metrics.json) |
| **Champion: Isotonic Calibrated LGBM** | OOT PR-AUC (95% CI) | **0.7332** `[0.7135, 0.7535]` | [evaluation_metrics.json](benchmarks/evaluation_metrics.json) |
| **Probability Calibration Gain** | Brier Score Reduction | **0.0874 → 0.0604 (-30.88%)** | [evaluation_metrics.json](benchmarks/evaluation_metrics.json) |
| **Cost-Utility Optimization ($T^*$)** | Net Retained Profit Lift | **+$16,194.00** (`T* = 0.14`) | [evaluation_metrics.json](benchmarks/evaluation_metrics.json) |
| **Local TreeSHAP (`tree_path_dependent`)** | Single-Request P50 / P95 | **1.14 ms / 1.24 ms** | [shap_benchmark.json](benchmarks/shap_benchmark.json) |
| **FastAPI `/v1/predict` (250 reqs)** | P50 / P95 / P99 Latency | **5.20 ms / 7.71 ms / 10.55 ms** | [api_latency_benchmark.json](benchmarks/api_latency_benchmark.json) |
| **FastAPI `/v1/predict/{id}` (Cached)** | P50 / P95 Latency | **5.70 ms / 7.88 ms** | [api_latency_benchmark.json](benchmarks/api_latency_benchmark.json) |

---

## 3. System Architecture

```
[Data Sources: Kaggle KKBox 21M+ CSVs / Hugging Face Parquet / Synthetic Cohort]
                                      │
                                      ▼
               [Phase 1: Ingestion & OOT Temporal Split]
         (Train/Val Cutoff: 2017-02-28 | Unseen OOT Test: 2017-03-31)
                                      │
                                      ▼
          [Phase 2: Polars Lazy Streaming Feature Engineering]
     ├── Sanitized Demographics (Age bounds [14, 85], City Freq, Tenure)
     ├── RFM & Billing Friction (Auto-Renew 1→0 Volatility, Discount Elasticity)
     ├── Usage Velocity (7d-vs-30d Daily Seconds, Completion & Diversity Ratios)
     └── Inferred Proxy tNPS (0–10 Behavioral Sentiment Score)
                                      │
                                      ▼
            [Phase 3: Training, Calibration & Cost-Utility]
     ├── Baseline (Balanced LogReg) vs. Champion (LightGBM GOSS + scale_pos_weight)
     ├── Held-Out Validation Isotonic Calibration (44–31% Brier Error Reduction)
     └── Net Retained Revenue Sweep -> Optimal Threshold T* = 0.14
                                      │
                                      ▼
             [Phase 4: TreeSHAP & Next-Best-Action (NBA)]
     └── Exact Local Attributions (ϕ_i) + CLV/tNPS Prescriptive Policy Matrix
                                      │
                                      ▼
         [Phase 5 & 6: Async FastAPI, Docker & PSI Drift Monitor]
     └── Pre-warmed RAM Registry + Non-blocking Threadpool (< 8ms P95 SLA)
```

---

## 4. Model Diagnostic Plots

| Precision-Recall Curve (OOT) | Isotonic Calibration Reliability |
| :---: | :---: |
| ![PR Curve](benchmarks/plots/pr_curve_comparison.png) | ![Calibration Curve](benchmarks/plots/calibration_reliability_curve.png) |

| Cost-Utility Profit Curve ($T^*$) | Global TreeSHAP Drivers |
| :---: | :---: |
| ![Cost Utility](benchmarks/plots/cost_utility_threshold_curve.png) | ![SHAP Summary](benchmarks/plots/shap_global_summary.png) |

---

## 5. Quickstart & End-to-End Execution

### Local Setup (`uv` or `pip`)
```bash
git clone https://github.com/athrvmrjkr/kkbox-retention-intelligence.git
cd kkbox-retention-intelligence

python -m venv .venv
# Windows: .venv\Scripts\activate | Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

### Run Full ML Pipeline & Benchmarks
```bash
# 1. Ingestion & Temporal Split (supports --source synthetic | hf | local_csv)
python src/data_pipeline.py --source synthetic

# 2. Polars Streaming Feature Engineering (fits medians/encoders strictly on train)
python src/feature_engineering.py

# 3. Train Baseline + LightGBM GOSS + Isotonic Calibrator
python src/train.py

# 4. Evaluate on OOT Test Set + Cost-Utility T* Optimization
python src/evaluate.py

# 5. Generate TreeSHAP Plots & PSI Drift Audit
python src/explain.py
python src/monitoring.py

# 6. Benchmark FastAPI Serving Latency (250 requests)
python -m scripts.benchmark_api
```

### Cloud Ingestion (Kaggle 21M+ Records → Hugging Face Hub, Zero Local Download)
Paste [scripts/kaggle_to_hf.py](scripts/kaggle_to_hf.py) inside a Kaggle Notebook attached to the KKBox Churn Prediction Challenge with `HF_TOKEN` set, then pull directly:
```bash
python src/data_pipeline.py --source hf
```

---

## 6. FastAPI Serving & Docker Deployment

```bash
# Run locally
uvicorn app.main:app --host 0.0.0.0 --port 8000

# Or build & run multi-stage production container
docker build -t telecom-cvm-nba:latest .
docker run -p 8000:8000 telecom-cvm-nba:latest
```

### Example API Request (`POST /v1/predict`)
```bash
curl -X POST "http://127.0.0.1:8000/v1/predict" \
  -H "Content-Type: application/json" \
  -d '{
    "customer_id": "VOIS_0049281",
    "tenure_days": 180,
    "tx_arpu_mean": 149.0,
    "latest_is_auto_renew": 0,
    "auto_renew_volatility": 1,
    "has_previously_cancelled": 1,
    "usage_velocity_7_30": 0.0875
  }'
```

---

## 7. Verification & Tests

```bash
python -m pytest
# 13 passed: temporal leakage checks, train-only featurization, Proxy tNPS,
# NBA Detractor guardrails, PSI drift thresholds, and FastAPI sub-45ms P95 SLA.
```

## 8. License
MIT License.
