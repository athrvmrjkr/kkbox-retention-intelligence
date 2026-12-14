# Enterprise Telecom CVM Retention Intelligence & Next-Best-Action (NBA) Engine

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Polars Streaming](https://img.shields.io/badge/data-Polars%20Streaming-orange.svg)](https://docs.pola.rs/)
[![Engine: LightGBM GOSS](https://img.shields.io/badge/algorithm-LightGBM%20GOSS-green.svg)](https://lightgbm.readthedocs.io/)
[![Explainability: TreeSHAP](https://img.shields.io/badge/XAI-TreeSHAP-red.svg)](https://shap.readthedocs.io/)
[![Framework: FastAPI](https://img.shields.io/badge/serving-FastAPI-009688.svg)](https://fastapi.tiangolo.com)
[![Tests: 14 Passed](https://img.shields.io/badge/tests-14%20passed-brightgreen.svg)](#8-verification--tests)

**Author:** Atharva Mirajkar (MSc Data Science, Fergusson College, Pune)  
**Target Domain:** Telecom Customer Value Management (CVM) Analytics (_VOIS) & Digital Subscription Retention  
**Cloud Dataset:** [Hugging Face Hub (`athrvmrjkr/telecom-cvm-kkbox`)](https://huggingface.co/datasets/athrvmrjkr/telecom-cvm-kkbox)

---

## 1. Executive Summary & Business Impact

In subscription telecommunications, Customer Acquisition Cost (CAC) exceeds retention cost by **5x–7x**. Passive binary churn predictions fail in commercial operations because they neither quantify financial ROI nor tell customer-care agents *why* a subscriber is leaving or *what* offer to trigger.

This repository implements an end-to-end **Customer Value Management (CVM)** decision platform validated on the full **KKBox WSDM Subscription Dataset (`22,978,755` transactions, `18,396,362` daily telemetry logs, `6,769,473` members, `970,960` labeled subscribers at `8.99%` churn)**:

1. **Polars Lazy Streaming at 23M-Row Scale (16 GB RAM Safe):** Processes `22.98M` transactions and `18.40M` telemetry logs using `scan_parquet` column projection and `sink_parquet` streaming in **22.98s** (ingestion/split) and **18.88s** (26-feature engineering across `970,960` subscribers).
2. **Leakage-Safe Featurization & Temporal Validation:** Enforces strict observation cutoffs (`transaction_date <= cutoff`), deterministic cohort splits, and train-only fitted statistics (median age `[14, 85]`, city frequency encoding) applied unchanged to validation and holdout cohorts.
3. **Cost-Sensitive LightGBM GOSS + Isotonic Calibration:** Outperforms balanced Logistic Regression (`0.7131` PR-AUC) on imbalanced `9.07%` churn holdout data, achieving **0.9331 PR-AUC** (`0.9899` ROC-AUC) while post-hoc Isotonic Regression cuts Brier calibration error by **44.87%** (`0.0320 → 0.0176`).
4. **Cost-Utility Threshold Optimization ($T^*$):** Sweeps thresholds against $\text{Net Profit}(T) = \text{TP}(T)\cdot(\text{CLV}\cdot r - C_{\text{offer}}) - \text{FP}(T)\cdot C_{\text{offer}}$ to isolate $T^* = 0.18$, generating **+$31,284.00 net retained profit lift** over a naive `0.50` cutoff (and avoiding `-$1.15M` loss from blanket offers).
5. **TreeSHAP + Prescriptive NBA & Proxy tNPS Guardrails:** Sub-2ms local Shapley attributions route subscribers to targeted interventions (UPI auto-pay cashback, 5GB service recovery booster, 12-month lock-in discount, or convergence cross-sell) while ensuring high-risk Detractors never receive irritating up-sell offers.
6. **Sub-45ms Async FastAPI Serving & Drift Monitoring:** In-memory model/SHAP/Parquet caching + `run_in_threadpool` non-blocking inference delivers **9.38ms P95 latency** (`POST /v1/predict`) and **1.72ms P95 TreeSHAP**, packaged in a multi-stage non-root Docker container with automated **PSI (Population Stability Index)** drift checks.

---

## 2. Empirical Benchmark Summary (Real 22.98M KKBox WSDM Dataset)

| Component / Model | Scope / Metric | Measured Result | Reference Artifact |
| :--- | :--- | :---: | :--- |
| **Phase 1: Ingestion & Split (Polars)** | `22.98M` tx + `18.40M` logs (`970,960` users) | **22.98s** | [data_pipeline_benchmark.json](benchmarks/data_pipeline_benchmark.json) |
| **Phase 2: Polars vs. Pandas (`50K` Real KKBox)** | `50K` users (`840K` tx + `696K` logs) | **0.413s vs. 2.334s** (**5.65x faster**, `-82.3%`) | [polars_vs_pandas_benchmark.json](benchmarks/polars_vs_pandas_benchmark.json) |
| **Phase 2: Full Feature Pipeline (Polars)** | `970,960` subscribers (26 features) | **18.88s** (`19.75s` total) | [feature_engineering_benchmark.json](benchmarks/feature_engineering_benchmark.json) |
| **Baseline: Logistic Regression (L2)** | Holdout (`145,644` rows) PR-AUC / Brier | `0.7131` / `0.0982` | [evaluation_metrics.json](benchmarks/evaluation_metrics.json) |
| **Champion: Raw LightGBM (GOSS)** | Holdout PR-AUC / Brier | `0.9372` / `0.0320` | [evaluation_metrics.json](benchmarks/evaluation_metrics.json) |
| **Champion: Isotonic Calibrated LGBM** | Holdout PR-AUC (95% CI) | **0.9331** `[0.9300, 0.9360]` | [evaluation_metrics.json](benchmarks/evaluation_metrics.json) |
| **Probability Calibration Gain** | Brier Score Error Reduction | **0.0320 → 0.0176 (-44.87%)** | [evaluation_metrics.json](benchmarks/evaluation_metrics.json) |
| **Cost-Utility Optimization ($T^*$)** | Net Retained Profit Lift (`145K` cohort) | **+$31,284.00** (`T* = 0.18`) | [evaluation_metrics.json](benchmarks/evaluation_metrics.json) |
| **Local TreeSHAP (`tree_path_dependent`)** | Single-Request P50 / P95 | **1.20 ms / 1.72 ms** | [shap_benchmark.json](benchmarks/shap_benchmark.json) |
| **FastAPI `POST /v1/predict`** | P50 / P95 / P99 Latency (`250` reqs) | **6.63 ms / 9.38 ms / 12.05 ms** | [api_latency_benchmark.json](benchmarks/api_latency_benchmark.json) |
| **FastAPI `GET /v1/predict/{id}`** | Cached O(1) P50 / P95 Latency | **6.67 ms / 9.72 ms** | [api_latency_benchmark.json](benchmarks/api_latency_benchmark.json) |

> **Temporal Leakage & Observation Cutoff Ablation (`145,644` OOT Holdout, `9.07%` Churn):**  
> Verified across three strict chronological cutoffs in [temporal_ablation_benchmark.json](benchmarks/temporal_ablation_benchmark.json):  
> 1. **Pre-March Early Warning (`tx <= 2017-02-28`, `logs <= 2017-02-28`):** **`0.6732` PR-AUC** (`0.9057` ROC-AUC, `0.0463` Brier, `+$83,715.00` profit lift at $T^*=0.16$) — zero March signals.  
> 2. **Pre-Renewal Billing + March 7d-vs-30d Velocity (`tx <= 2017-02-28`, `logs <= 2017-03-31`):** **`0.7434` PR-AUC** (`0.9367` ROC-AUC, `0.0394` Brier, `+$36,243.00` lift at $T^*=0.21$) — proves **`+0.0702` PR-AUC lift** purely from usage decay prior to March billing updates.  
> 3. **Official KKBox Stage-2 Cutoff (`tx <= 2017-03-31`, `logs <= 2017-03-31`):** **`0.9331` PR-AUC** (`0.9899` ROC-AUC, `0.0176` Brier, `+$31,284.00` lift at $T^*=0.18$).

---

## 3. System Architecture

```
[Cloud Data: Hugging Face Datasets Hub (athrvmrjkr/telecom-cvm-kkbox)]
           (22.98M Transactions | 18.40M Logs | 6.77M Members)
                                      │
                                      ▼
               [Phase 1: Polars Streaming Ingestion & Split]
         (Train: 679,672 | Val: 145,644 | Holdout: 145,644 | Churn: 8.99%)
                                      │
                                      ▼
          [Phase 2: Polars Lazy Streaming Feature Engineering]
     ├── Sanitized Demographics (Age bounds [14, 85], City Freq, Null Imputation)
     ├── RFM & Billing Friction (Auto-Renew 1→0 Volatility, Discount Elasticity)
     ├── Usage Velocity (7d-vs-30d Daily Seconds, Completion & Diversity Ratios)
     └── Inferred Proxy tNPS (0–10 Behavioral Sentiment Score)
                                      │
                                      ▼
            [Phase 3: Training, Calibration & Cost-Utility]
     ├── Baseline (Balanced LogReg) vs. Champion (LightGBM GOSS + scale_pos_weight)
     ├── Held-Out Validation Isotonic Calibration (-44.87% Brier Error)
     └── Net Retained Revenue Sweep -> Optimal Threshold T* = 0.18
                                      │
                                      ▼
             [Phase 4: TreeSHAP & Next-Best-Action (NBA)]
     └── Exact Local Attributions (ϕ_i) + CLV/tNPS Prescriptive Policy Matrix
                                      │
                                      ▼
         [Phase 5 & 6: Async FastAPI, Docker & PSI Drift Monitor]
     └── Pre-warmed RAM Registry + Non-blocking Threadpool (< 10ms P95 SLA)
```

---

## 4. Dataset Schema & Categorized Feature Catalog

All raw tables are hosted as Snappy-compressed Parquet on Hugging Face (`athrvmrjkr/telecom-cvm-kkbox`), converted directly from KKBox WSDM via [scripts/kaggle_to_hf.py](scripts/kaggle_to_hf.py) and transformed into `26` leakage-safe features in [src/feature_engineering.py](src/feature_engineering.py).

### 4.1 Raw Source Features Across the Full Dataset Pool

| Source Table | Scale | Date Span | Exact Columns & Data Types |
| :--- | :---: | :---: | :--- |
| **`targets.parquet`** (`train_v2`) | `970,960` rows (`8.99%` churn) | April 2017 churn | `msno` (`String`), `is_churn` (`Int64`) |
| **`members.parquet`** (`members_v3`) | `6,769,473` rows | Static profile | `msno` (`String`), `city` (`Int64`), `bd` (`Int64`, age with outliers), `gender` (`String`), `registered_via` (`Int64`), `registration_init_time` (`String`, `%Y%m%d`) |
| **`transactions.parquet`** (`transactions` + `_v2`) | `22,978,755` rows | `20150101` → `20170331` | `msno` (`String`), `payment_method_id` (`Int64`), `payment_plan_days` (`Int64`), `plan_list_price` (`Int64`), `actual_amount_paid` (`Int64`), `is_auto_renew` (`Int64`), `transaction_date` (`String`), `membership_expire_date` (`String`), `is_cancel` (`Int64`) |
| **`user_logs.parquet`** (`user_logs_v2`, daily agg) | `18,396,362` rows | `20170301` → `20170331` | `msno` (`String`), `date` (`String`), `total_secs` (`Float64`), `num_100` (`Int64`), `num_unq` (`Int64`) |

> *Note:* Raw `payment_method_id` is preserved in `transactions.parquet`, while Polars column projection selects the 8 billing/churn columns needed during RFM aggregation.

### 4.2 Categorized Engineered Features (`26` Total)

**`25` Model Features** feed Logistic Regression & LightGBM GOSS; **`1` Policy Feature** (`proxy_tnps_score`) is held out from `NON_FEATURE_COLS` in [src/train.py](src/train.py) and reserved exclusively for Next-Best-Action guardrails in [src/nba_engine.py](src/nba_engine.py).

#### Category A — Sanitized Demographics & Tenure (`7` Model Features · Fit Strictly on Train)
| Feature | Definition / Formula | Null / Outlier Handling |
| :--- | :--- | :--- |
| `city` | Numeric geographic city code | Fallback `-1` if absent from `members` |
| `city_freq` | Train-fitted city prevalence ratio (`count / N_train`) | Unseen/missing mapped to `0.01` |
| `registered_via` | Acquisition / signup channel ID | Fallback `-1` if missing |
| `gender_encoded` | Ordinal encoding (`male=1`, `female=2`, null/other=`0`) | Default `0` |
| `age_imputed` | Validated `bd` inside `[14, 85]` | Outliers/nulls imputed with train median (`28.0`) |
| `is_age_outlier` | Binary anomaly flag (`1` if `bd < 14`, `bd > 85`, or null) | `1` if missing from `members` |
| `tenure_days` | `(cutoff_dt - registration_init_time)` in days | Fallback train median tenure (`365` baseline) |

#### Category B — RFM & Billing Friction (`11` Model Features · `transaction_date <= cutoff`)
| Feature | Definition / Formula | CVM Signal |
| :--- | :--- | :--- |
| `tx_frequency` | Count of historical billing events per `msno` | Purchase frequency (RFM-F) |
| `tx_monetary_total` | Cumulative `actual_amount_paid` | Historical CLV / Monetary spend (RFM-M) |
| `tx_arpu_mean` | Mean `actual_amount_paid` per transaction | Average Revenue Per User (CLV tiering) |
| `tx_discount_elasticity_mean` | Mean `(plan_list_price - actual_amount_paid) / (plan_list_price + 1e-5)` | Promo dependency & price sensitivity |
| `auto_renew_ratio` | Historical fraction of `is_auto_renew == 1` events | Billing payment stability |
| `latest_is_auto_renew` | Latest transaction `is_auto_renew` (`0` / `1`) | Active involuntary churn trigger |
| `auto_renew_volatility` | Sum of `is_auto_renew` `1 → 0` drops via `shift(1).over("msno")` | Friction / payment failure signal |
| `has_previously_cancelled` | `max(is_cancel)` across observation window | Explicit churn intent history |
| `latest_plan_is_short_term` | `1` if latest `payment_plan_days <= 30`, else `0` | Month-to-month fragility vs. 180d+ lock-in |
| `days_since_last_tx` | `(cutoff_dt - max(transaction_date))` in days | Transaction recency (RFM-R) |
| `days_until_expiration` | `(max(membership_expire_date) - cutoff_dt)` in days | Remaining paid entitlement runway |

#### Category C — 7d-vs-30d Usage Velocity & Engagement (`7` Model Features · `date <= cutoff`)
| Feature | Definition / Formula | CVM Signal |
| :--- | :--- | :--- |
| `mean_daily_secs_30d` | Mean daily `total_secs` across trailing 30d | Baseline engagement depth |
| `mean_daily_secs_7d` | Mean daily `total_secs` across trailing 7d | Recent consumption intensity |
| `usage_velocity_7_30` | `(mean_daily_secs_7d + 1e-4) / (mean_daily_secs_30d + 1e-4)` | Silent churn detector (`< 0.35` = acute drop) |
| `active_days_30d` | Active logged days in trailing 30-day window | Habit frequency |
| `inactivity_days_30d` | `clip(30 - active_days_30d, 0, 30)` | Dormancy severity |
| `completion_ratio_30d` | `total_num_100_30d / (total_secs_30d / 180.0 + 1e-4)` | Session satisfaction / quality proxy |
| `diversity_ratio_30d` | `total_num_unq_30d / (total_secs_30d / 180.0 + 1e-4)` | Catalog breadth & stickiness |

#### Category D — Behavioral Sentiment / NBA Policy Feature (`1` Guardrail Feature)
| Feature | Definition / Formula | Operational Role |
| :--- | :--- | :--- |
| `proxy_tnps_score` | Clipped `[0, 10]` score starting at `8.0`: `-2.5` if `latest_is_auto_renew == 0`, `-3.0` if `active_days_30d > 0 & usage_velocity_7_30 < 0.35`, `-3.5` if `has_previously_cancelled == 1`, `+1.0` if `tenure_days > 730`, `+1.0` if `completion_ratio_30d > 0.75` | Segments `Detractor (<=6.0)`, `Passive (<9.0)`, `Promoter (>=9.0)` inside [src/nba_engine.py](src/nba_engine.py); enforces **0 up-sells to Detractors** |

---

## 5. Model Diagnostic Plots

| Precision-Recall Curve | Isotonic Calibration Reliability |
| :---: | :---: |
| ![PR Curve](benchmarks/plots/pr_curve_comparison.png) | ![Calibration Curve](benchmarks/plots/calibration_reliability_curve.png) |

| Cost-Utility Profit Curve ($T^*$) | Global TreeSHAP Drivers |
| :---: | :---: |
| ![Cost Utility](benchmarks/plots/cost_utility_threshold_curve.png) | ![SHAP Summary](benchmarks/plots/shap_global_summary.png) |

---

## 6. Quickstart & End-to-End Execution

### Local Setup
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
# 1. Ingestion & Split (pull real 22.98M KKBox Parquet from Hugging Face, or use --source synthetic)
python src/data_pipeline.py --source hf

# 2. Polars Streaming Feature Engineering (fits medians/encoders strictly on train)
python src/feature_engineering.py

# 3. Train Baseline + LightGBM GOSS + Isotonic Calibrator
python src/train.py

# 4. Evaluate on Holdout + Cost-Utility T* Optimization
python src/evaluate.py

# 5. Generate TreeSHAP Plots & PSI Drift Audit
python src/explain.py
python src/monitoring.py

# 6. Benchmark FastAPI Serving Latency (250 requests) & Reproducible Ablations
python -m scripts.benchmark_api
python scripts/benchmark_polars_vs_pandas.py
python scripts/benchmark_temporal_ablation.py

# 7. Print Executive CLI Project Summary
python project_summary.py
```

---

## 7. FastAPI Serving & Docker Deployment

```bash
# Run locally (Interactive Decision Cockpit UI at http://127.0.0.1:8000/ and Swagger at /docs)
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

## 8. Verification & Tests

```bash
python -m pytest
# 14 passed: temporal leakage checks, train-only featurization, Proxy tNPS,
# NBA T* threshold alignment & Detractor guardrails, PSI drift, and FastAPI sub-45ms P95 SLA.
```

## 9. License
MIT License.
