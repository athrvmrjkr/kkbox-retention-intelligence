"""Generate industry-standard Excalidraw architecture & step-by-step flow diagrams.

Produces `architecture.excalidraw` with two side-by-side diagrams separated by
a generous gutter:
    1. Left: End-to-End Enterprise Telecom CVM System Architecture & Benchmarks
    2. Right: Step-by-Step Execution Flow ("What Happens & How" — Offline & Online)

All text labels are bound (`containerId`) inside mathematically sized boxes so
every line fits cleanly with comfortable padding and zero overlap.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parent.parent


class ExcalidrawBuilder:
    """Helper to construct valid, collision-free Excalidraw v2 elements."""

    def __init__(self) -> None:
        self.elements: List[Dict[str, Any]] = []
        self._seq = 1
        self._seed = 1000

    def _next_id(self, prefix: str) -> str:
        eid = f"{prefix}_{self._seq}"
        self._seq += 1
        return eid

    def _next_seed(self) -> int:
        self._seed += 17
        return self._seed

    def add_text(
        self,
        x: float,
        y: float,
        text: str,
        font_size: int = 22,
        stroke_color: str = "#0f172a",
        text_align: str = "left",
        font_family: int = 1,
    ) -> str:
        """Add a standalone header or annotation text element."""
        lines = text.split("\n")
        max_chars = max(len(line) for line in lines) if lines else 1
        w = max(120, max_chars * font_size * 0.58 + 20)
        h = len(lines) * font_size * 1.28 + 8
        eid = self._next_id("txt")
        self.elements.append({
            "id": eid,
            "type": "text",
            "x": x,
            "y": y,
            "width": w,
            "height": h,
            "angle": 0,
            "strokeColor": stroke_color,
            "backgroundColor": "transparent",
            "fillStyle": "solid",
            "strokeWidth": 1,
            "strokeStyle": "solid",
            "roughness": 0,
            "opacity": 100,
            "groupIds": [],
            "frameId": None,
            "roundness": None,
            "seed": self._next_seed(),
            "version": 1,
            "versionNonce": self._next_seed(),
            "isDeleted": False,
            "boundElements": None,
            "updated": 1734080000000,
            "link": None,
            "locked": False,
            "text": text,
            "fontSize": font_size,
            "fontFamily": font_family,
            "textAlign": text_align,
            "verticalAlign": "top",
            "containerId": None,
            "originalText": text,
            "autoResize": True,
            "lineHeight": 1.25,
        })
        return eid

    def add_zone(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        stroke_color: str = "#94a3b8",
        bg_color: str = "#f8fafc",
    ) -> str:
        """Add a dashed background container zone for grouping phases."""
        eid = self._next_id("zone")
        self.elements.append({
            "id": eid,
            "type": "rectangle",
            "x": x,
            "y": y,
            "width": w,
            "height": h,
            "angle": 0,
            "strokeColor": stroke_color,
            "backgroundColor": bg_color,
            "fillStyle": "solid",
            "strokeWidth": 1.5,
            "strokeStyle": "dashed",
            "roughness": 0,
            "opacity": 75,
            "groupIds": [],
            "frameId": None,
            "roundness": {"type": 3},
            "seed": self._next_seed(),
            "version": 1,
            "versionNonce": self._next_seed(),
            "isDeleted": False,
            "boundElements": [],
            "updated": 1734080000000,
            "link": None,
            "locked": False,
        })
        return eid

    def add_box(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        label: str,
        stroke_color: str = "#1e293b",
        bg_color: str = "#ffffff",
        font_size: int = 14,
        text_color: str = "#0f172a",
    ) -> Tuple[str, float, float, float, float]:
        """Add a rounded rectangle with bound centered text guaranteed to fit."""
        lines = label.split("\n")
        max_chars = max(len(line) for line in lines) if lines else 1
        needed_w = max_chars * (font_size * 0.56) + 36
        needed_h = len(lines) * (font_size * 1.32) + 26
        box_w = max(w, needed_w)
        box_h = max(h, needed_h)

        rect_id = self._next_id("box")
        text_id = self._next_id("btxt")

        text_w = box_w - 24
        text_h = len(lines) * (font_size * 1.25)

        self.elements.append({
            "id": rect_id,
            "type": "rectangle",
            "x": x,
            "y": y,
            "width": box_w,
            "height": box_h,
            "angle": 0,
            "strokeColor": stroke_color,
            "backgroundColor": bg_color,
            "fillStyle": "solid",
            "strokeWidth": 2,
            "strokeStyle": "solid",
            "roughness": 0,
            "opacity": 100,
            "groupIds": [],
            "frameId": None,
            "roundness": {"type": 3},
            "seed": self._next_seed(),
            "version": 1,
            "versionNonce": self._next_seed(),
            "isDeleted": False,
            "boundElements": [{"id": text_id, "type": "text"}],
            "updated": 1734080000000,
            "link": None,
            "locked": False,
        })

        self.elements.append({
            "id": text_id,
            "type": "text",
            "x": x + 12,
            "y": y + (box_h - text_h) / 2,
            "width": text_w,
            "height": text_h,
            "angle": 0,
            "strokeColor": text_color,
            "backgroundColor": "transparent",
            "fillStyle": "solid",
            "strokeWidth": 1,
            "strokeStyle": "solid",
            "roughness": 0,
            "opacity": 100,
            "groupIds": [],
            "frameId": None,
            "roundness": None,
            "seed": self._next_seed(),
            "version": 1,
            "versionNonce": self._next_seed(),
            "isDeleted": False,
            "boundElements": None,
            "updated": 1734080000000,
            "link": None,
            "locked": False,
            "text": label,
            "fontSize": font_size,
            "fontFamily": 1,
            "textAlign": "center",
            "verticalAlign": "middle",
            "containerId": rect_id,
            "originalText": label,
            "autoResize": True,
            "lineHeight": 1.25,
        })
        return rect_id, x, y, box_w, box_h

    def add_arrow(
        self,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        stroke_color: str = "#475569",
        stroke_style: str = "solid",
        start_id: str | None = None,
        end_id: str | None = None,
    ) -> str:
        """Add a directional connector arrow cleanly between coordinates."""
        eid = self._next_id("arr")
        dx = x2 - x1
        dy = y2 - y1
        self.elements.append({
            "id": eid,
            "type": "arrow",
            "x": x1,
            "y": y1,
            "width": abs(dx),
            "height": abs(dy),
            "angle": 0,
            "strokeColor": stroke_color,
            "backgroundColor": "transparent",
            "fillStyle": "solid",
            "strokeWidth": 2,
            "strokeStyle": stroke_style,
            "roughness": 0,
            "opacity": 100,
            "groupIds": [],
            "frameId": None,
            "roundness": {"type": 2},
            "seed": self._next_seed(),
            "version": 1,
            "versionNonce": self._next_seed(),
            "isDeleted": False,
            "boundElements": None,
            "updated": 1734080000000,
            "link": None,
            "locked": False,
            "points": [[0, 0], [dx, dy]],
            "lastCommittedPoint": None,
            "startBinding": (
                {"elementId": start_id, "focus": 0, "gap": 4} if start_id else None
            ),
            "endBinding": (
                {"elementId": end_id, "focus": 0, "gap": 4} if end_id else None
            ),
            "startArrowhead": None,
            "endArrowhead": "arrow",
        })
        return eid


def build_architecture_excalidraw() -> Dict[str, Any]:
    """Assemble Left (System Architecture) and Right (Step-by-Step Working Flow)."""
    b = ExcalidrawBuilder()

    # =========================================================================
    # DIAGRAM 1 (LEFT: x = 40 .. 1140) — END-TO-END SYSTEM ARCHITECTURE
    # =========================================================================
    b.add_zone(20, 20, 1210, 1080, stroke_color="#64748b", bg_color="#f8fafc")
    b.add_text(
        48,
        36,
        "1. SYSTEM ARCHITECTURE — Enterprise Telecom CVM Churn & Next-Best-Action Engine",
        font_size=22,
        stroke_color="#0f172a",
    )
    b.add_text(
        48,
        68,
        "22.98M Transactions | 18.40M Daily Logs | 970,960 Subscribers | <10ms P95 FastAPI + Docker Serving",
        font_size=14,
        stroke_color="#475569",
    )

    # Layer 0: Cloud Lake
    l0_id, l0_x, l0_y, l0_w, l0_h = b.add_box(
        105,
        108,
        840,
        92,
        "CLOUD DATA LAKE: Hugging Face Hub (athrvmrjkr/telecom-cvm-kkbox)\n"
        "Snappy Apache Parquet: 22,978,755 Transactions | 18,396,362 Logs | 6,769,473 Members | 970,960 Targets (8.99% Churn)",
        stroke_color="#0284c7",
        bg_color="#e0f2fe",
        font_size=14,
    )

    # Layer 1: Phase 1 Ingestion
    l1_id, l1_x, l1_y, l1_w, l1_h = b.add_box(
        105,
        246,
        840,
        96,
        "PHASE 1 — Polars Streaming Ingestion & Cutoff Gate (src/data_pipeline.py | 22.98s)\n"
        "scan_parquet + sink_parquet | Strict Cutoff tx & logs <= 20170331 | Cohort Split: 679,672 Train / 145,644 Val / 145,644 Holdout",
        stroke_color="#2563eb",
        bg_color="#dbeafe",
        font_size=14,
    )
    b.add_arrow(l0_x + l0_w / 2, l0_y + l0_h, l1_x + l1_w / 2, l1_y, start_id=l0_id, end_id=l1_id)

    # Layer 2: Phase 2 Feature Engineering
    l2_id, l2_x, l2_y, l2_w, l2_h = b.add_box(
        95,
        388,
        900,
        110,
        "PHASE 2 — Leakage-Safe Polars Lazy Feature Store (src/feature_engineering.py | 50K: 0.413s [5.65x vs Pandas] | Full 971K: 18.88s)\n"
        "Train-Only Fit (median age [14,85], city freq) -> 26 Features:\n"
        "Demographics & Tenure | RFM Billing Friction (auto-renew 1->0 volatility, elasticity) | 7d-vs-30d Usage Velocity | Proxy tNPS (0-10)",
        stroke_color="#7c3aed",
        bg_color="#ede9fe",
        font_size=14,
    )
    b.add_arrow(l1_x + l1_w / 2, l1_y + l1_h, l2_x + l2_w / 2, l2_y, start_id=l1_id, end_id=l2_id)

    # Layer 3: Modeling, Calibration, Cost-Utility (3 cards side by side)
    m1_id, m1_x, m1_y, m1_w, m1_h = b.add_box(
        52,
        548,
        345,
        148,
        "PHASE 3A — Baseline vs Champion\n"
        "(src/train.py | 21.54s)\n"
        "Balanced L2 LogReg: 0.7131 PR-AUC\n"
        "LightGBM GOSS (scale_pos_weight=10.15):\n"
        "0.9331 PR-AUC | 0.9899 ROC-AUC\n"
        "Pre-Renewal Ablation (Feb 28): 0.7434",
        stroke_color="#059669",
        bg_color="#d1fae5",
        font_size=13,
    )
    m2_id, m2_x, m2_y, m2_w, m2_h = b.add_box(
        420,
        548,
        335,
        148,
        "PHASE 3B — Isotonic Calibration\n"
        "(Held-Out Val Split n=145,644)\n"
        "Fits monotonic mapping strictly on Val\n"
        "Brier Error: 0.0320 -> 0.0176 (-44.87%)\n"
        "Eliminates scale_pos_weight odds skew\n"
        "Ensures true expected value E[Churn]",
        stroke_color="#0d9488",
        bg_color="#ccfbf1",
        font_size=13,
    )
    m3_id, m3_x, m3_y, m3_w, m3_h = b.add_box(
        778,
        548,
        355,
        148,
        "PHASE 3C — Cost-Utility Optimizer\n"
        "(src/evaluate.py | CLV=$120, C=$15)\n"
        "Profit(T) = TP*(CLV*0.65 - C) - FP*C\n"
        "Optimal Threshold: T* = 0.18\n"
        "Net Lift vs 0.50: +$31,284.00\n"
        "Avoids -$1.15M Blanket Offer Loss",
        stroke_color="#d97706",
        bg_color="#fef3c7",
        font_size=13,
    )
    b.add_arrow(l2_x + l2_w * 0.25, l2_y + l2_h, m1_x + m1_w / 2, m1_y, start_id=l2_id, end_id=m1_id)
    b.add_arrow(m1_x + m1_w, m1_y + m1_h / 2, m2_x, m2_y + m2_h / 2, start_id=m1_id, end_id=m2_id)
    b.add_arrow(m2_x + m2_w, m2_y + m2_h / 2, m3_x, m3_y + m3_h / 2, start_id=m2_id, end_id=m3_id)

    # Layer 4: Explainability & NBA Engine (2 cards side by side)
    x1_id, x1_x, x1_y, x1_w, x1_h = b.add_box(
        85,
        746,
        465,
        134,
        "PHASE 4A — Exact TreeSHAP XAI (src/explain.py)\n"
        "shap.TreeExplainer (tree_path_dependent perturbation)\n"
        "P50 = 1.204ms | P95 = 1.722ms per subscriber\n"
        "Top Drivers: days_until_expiration, days_since_last_tx,\n"
        "has_previously_cancelled, tx_arpu_mean, auto_renew_ratio",
        stroke_color="#e11d48",
        bg_color="#ffe4e6",
        font_size=13,
    )
    x2_id, x2_x, x2_y, x2_w, x2_h = b.add_box(
        595,
        746,
        510,
        134,
        "PHASE 4B — Prescriptive NBA Engine (src/nba_engine.py)\n"
        "Routes T* (>=0.18) + CLV Tier + Top SHAP Driver + Proxy tNPS\n"
        "7 Actions: UPI Cashback | 5GB Recovery | 12m Lock-In |\n"
        "Care Callback | App Nudge | Loyalty Perk | Family Bundle Upsell\n"
        "Guardrail: 0 Detractors routed to up-sells",
        stroke_color="#db2777",
        bg_color="#fce7f3",
        font_size=13,
    )
    b.add_arrow(m2_x + m2_w * 0.35, m2_y + m2_h, x1_x + x1_w * 0.6, x1_y, start_id=m2_id, end_id=x1_id)
    b.add_arrow(m3_x + m3_w * 0.45, m3_y + m3_h, x2_x + x2_w * 0.65, x2_y, start_id=m3_id, end_id=x2_id)
    b.add_arrow(x1_x + x1_w, x1_y + x1_h / 2, x2_x, x2_y + x2_h / 2, start_id=x1_id, end_id=x2_id)

    # Layer 5: Serving, UI & Monitoring (3 cards)
    s1_id, s1_x, s1_y, s1_w, s1_h = b.add_box(
        52,
        932,
        355,
        132,
        "PHASE 5A — Async FastAPI Serving\n"
        "(app/main.py | app/schemas.py)\n"
        "Lifespan 50K RAM Parquet Cache (O(1))\n"
        "run_in_threadpool CPU offload\n"
        "POST /v1/predict: 9.383ms P95 (<45ms)\n"
        "GET /v1/predict/{id}: 9.716ms P95",
        stroke_color="#0284c7",
        bg_color="#e0f2fe",
        font_size=13,
    )
    s2_id, s2_x, s2_y, s2_w, s2_h = b.add_box(
        428,
        932,
        345,
        132,
        "PHASE 5B — Live Demo Cockpit & UI\n"
        "(app/demo_ui.py | / & /demo)\n"
        "Zero-CDN interactive CVM cockpit\n"
        "What-if sliders + 8 cached KKBox users\n"
        "TreeSHAP bars, Eval Summary & Flow\n"
        "Swagger OpenAPI docs at /docs",
        stroke_color="#4f46e5",
        bg_color="#e0e7ff",
        font_size=13,
    )
    s3_id, s3_x, s3_y, s3_w, s3_h = b.add_box(
        795,
        932,
        340,
        132,
        "PHASE 6 — Docker & PSI Drift Audit\n"
        "(Dockerfile | src/monitoring.py)\n"
        "Multi-stage python:3.11-slim (377MB)\n"
        "Non-root cvmuser + 14 pytest passing\n"
        "PSI Drift: 24/25 stable (<0.0001)\n"
        "Alert: tenure_days PSI = 0.2926",
        stroke_color="#475569",
        bg_color="#e2e8f0",
        font_size=13,
    )
    b.add_arrow(x1_x + x1_w * 0.4, x1_y + x1_h, s1_x + s1_w * 0.5, s1_y, start_id=x1_id, end_id=s1_id)
    b.add_arrow(x2_x + x2_w * 0.25, x2_y + x2_h, s2_x + s2_w * 0.5, s2_y, start_id=x2_id, end_id=s2_id)
    b.add_arrow(x2_x + x2_w * 0.75, x2_y + x2_h, s3_x + s3_w * 0.5, s3_y, start_id=x2_id, end_id=s3_id)

    # =========================================================================
    # DIAGRAM 2 (RIGHT: x = 1360 .. 2480 — separated by clean 200px gutter)
    # STEP-BY-STEP EXECUTION FLOW ("WHAT IS HAPPENING & HOW")
    # =========================================================================
    rx = 1450
    b.add_zone(rx - 20, 20, 1230, 1080, stroke_color="#0ea5e9", bg_color="#f0f9ff")
    b.add_text(
        rx + 8,
        36,
        "2. STEP-BY-STEP EXECUTION FLOW — What Is Happening & How (Offline vs. Real-Time)",
        font_size=22,
        stroke_color="#0c4a6e",
    )
    b.add_text(
        rx + 8,
        68,
        "Left Lane: Leakage-Free Batch Training & Economic Tuning | Right Lane: Sub-10ms Online Inference & Decision Loop",
        font_size=14,
        stroke_color="#0369a1",
    )

    # Column Headers
    b.add_text(rx + 60, 110, "OFFLINE TRAINING & VERIFICATION PIPELINE", font_size=16, stroke_color="#1d4ed8")
    b.add_text(rx + 650, 110, "REAL-TIME ONLINE INFERENCE FLOW (<10ms)", font_size=16, stroke_color="#047857")

    # Offline Steps (Left Lane)
    off_steps = [
        (
            "STEP 1: Temporal Cutoff & Cohort Split\n"
            "WHAT: Mask raw 22.98M tx & 18.40M logs before April renewal.\n"
            "HOW: Polars scan_parquet filters transaction_date <= 20170331,\n"
            "hashes msno deterministically into 70/15/15 Parquet sinks (22.98s).",
            "#2563eb",
            "#dbeafe",
        ),
        (
            "STEP 2: Zero-Leakage Streaming Feature Engineering\n"
            "WHAT: Build 26 demographic, RFM, velocity & Proxy tNPS signals.\n"
            "HOW: Semi-join cohort first; fit age median (28.0) & city freq ONLY\n"
            "on Train; project columns via streaming engine (5.65x faster vs Pandas).",
            "#7c3aed",
            "#ede9fe",
        ),
        (
            "STEP 3: Cost-Sensitive Training & Calibration\n"
            "WHAT: Handle 10:1 imbalance & fix tree probability skew.\n"
            "HOW: Train LightGBM GOSS (scale_pos_weight=10.15, 220 trees),\n"
            "then fit IsotonicRegression strictly on Val (-44.87% Brier error).",
            "#059669",
            "#d1fae5",
        ),
        (
            "STEP 4: Profit Sweep (T*) & Leakage Ablation\n"
            "WHAT: Replace 0.50 cutoff with commercial ROI & audit leakage.\n"
            "HOW: Sweep Profit(T) -> T*=0.18 (+$31.3K lift). Ablation proves\n"
            "0.6732 (Feb RFM) -> 0.7434 (+Mar Velocity) -> 0.9331 PR-AUC.",
            "#d97706",
            "#fef3c7",
        ),
        (
            "STEP 5: Artifact Persistence & PSI Drift Baseline\n"
            "WHAT: Freeze models, global XAI plots & distribution guardrails.\n"
            "HOW: Serialize champion_lgbm + calibrator joblib, save SHAP PNGs,\n"
            "and compute 10-bin PSI Train vs Holdout (flagging tenure_days=0.29).",
            "#475569",
            "#e2e8f0",
        ),
    ]

    off_boxes: List[Tuple[str, float, float, float, float]] = []
    curr_y = 148
    for text, sc, bg in off_steps:
        box = b.add_box(rx + 15, curr_y, 565, 148, text, stroke_color=sc, bg_color=bg, font_size=13)
        off_boxes.append(box)
        curr_y += 184

    for i in range(len(off_boxes) - 1):
        id1, x1, y1, w1, h1 = off_boxes[i]
        id2, x2, y2, w2, h2 = off_boxes[i + 1]
        b.add_arrow(x1 + w1 / 2, y1 + h1, x2 + w2 / 2, y2, stroke_color="#2563eb", start_id=id1, end_id=id2)

    # Online Steps (Right Lane)
    on_steps = [
        (
            "STEP 1: Lifespan Warm-Up Into RAM (Boot Once)\n"
            "WHAT: Eliminate cold model loading & disk I/O during live calls.\n"
            "HOW: FastAPI lifespan loads LightGBM, Isotonic Calibrator,\n"
            "TreeExplainer & 50,000 Parquet subscriber vectors into RAM.",
            "#0284c7",
            "#e0f2fe",
        ),
        (
            "STEP 2: Schema Validation & O(1) Lookup\n"
            "WHAT: Accept JSON subscriber payload or cached msno ID.\n"
            "HOW: Pydantic v2 checks real KKBox bounds (city >= -1); computes\n"
            "Proxy tNPS if omitted or fetches vector in O(1) from RAM map.",
            "#0891b2",
            "#cffafe",
        ),
        (
            "STEP 3: Async Non-Blocking Model Calibration\n"
            "WHAT: Score churn probability while keeping event loop free.\n"
            "HOW: AnyIO run_in_threadpool executes LightGBM predict_proba,\n"
            "then transforms raw score through IsotonicRegression.",
            "#0d9488",
            "#ccfbf1",
        ),
        (
            "STEP 4: Exact TreeSHAP Root-Cause Attribution\n"
            "WHAT: Identify why this subscriber is churning right now.\n"
            "HOW: Pre-warmed TreeExplainer (tree_path_dependent) returns\n"
            "top exact local Shapley feature contributions in ~1.2ms.",
            "#e11d48",
            "#ffe4e6",
        ),
        (
            "STEP 5: NBA Guardrail Matrix & Sub-10ms Response\n"
            "WHAT: Prescribe commercial action & stream to UI / CRM.\n"
            "HOW: Check prob >= T* (0.18), CLV, SHAP driver & tNPS Detractor\n"
            "lock; return JSON + live cockpit render (9.38ms P95 < 45ms SLA).",
            "#db2777",
            "#fce7f3",
        ),
    ]

    on_boxes: List[Tuple[str, float, float, float, float]] = []
    curr_y = 148
    for text, sc, bg in on_steps:
        box = b.add_box(rx + 615, curr_y, 565, 148, text, stroke_color=sc, bg_color=bg, font_size=13)
        on_boxes.append(box)
        curr_y += 184

    for i in range(len(on_boxes) - 1):
        id1, x1, y1, w1, h1 = on_boxes[i]
        id2, x2, y2, w2, h2 = on_boxes[i + 1]
        b.add_arrow(x1 + w1 / 2, y1 + h1, x2 + w2 / 2, y2, stroke_color="#059669", start_id=id1, end_id=id2)

    # Cross-handoff dashed arrow from Offline Step 5 -> Online Step 1 (Artifacts & Cache handoff)
    o5_id, o5_x, o5_y, o5_w, o5_h = off_boxes[-1]
    n1_id, n1_x, n1_y, n1_w, n1_h = on_boxes[0]
    b.add_arrow(
        o5_x + o5_w,
        o5_y + 30,
        n1_x,
        n1_y + n1_h - 30,
        stroke_color="#0284c7",
        stroke_style="dashed",
        start_id=o5_id,
        end_id=n1_id,
    )

    return {
        "type": "excalidraw",
        "version": 2,
        "source": "https://excalidraw.com",
        "elements": b.elements,
        "appState": {
            "gridSize": 20,
            "viewBackgroundColor": "#ffffff",
        },
        "files": {},
    }


def main() -> None:
    """Write `architecture.excalidraw` in the repository root."""
    doc = build_architecture_excalidraw()
    out_path = ROOT / "architecture.excalidraw"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2)
    print(f"Generated {out_path} with {len(doc['elements'])} Excalidraw elements.")


if __name__ == "__main__":
    main()
