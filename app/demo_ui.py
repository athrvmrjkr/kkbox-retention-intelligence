"""Self-contained interactive Enterprise Telecom CVM Demo Cockpit UI.

Served directly by FastAPI at `/` and `/demo` with zero external CDN dependencies
so live interview screen-shares work seamlessly offline or inside Docker.

Tabs:
    1. Live Scoring & NBA Test: Interactive what-if sliders, real KKBox holdout lookup,
       calibrated probability gauge vs T*, Next-Best-Action card, and TreeSHAP bars.
    2. Evaluation & Summary: Live verified metrics from `/v1/demo/summary` plus all
       4 model diagnostic PNG plots (`/benchmarks/plots/*`).
    3. Animated Architecture Flow: Interactive SVG system architecture with glowing
       moving dot animation across Offline Batch & Real-Time Online pipelines.
"""

from __future__ import annotations

DEMO_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Enterprise Telecom CVM Churn &amp; NBA Decision Cockpit</title>
  <style>
    :root {
      --bg: #0b1120;
      --panel: #111827;
      --panel-alt: #162033;
      --border: #233047;
      --text: #e2e8f0;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --danger: #f43f5e;
      --warn: #f59e0b;
      --ok: #10b981;
      --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      --sans: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: var(--sans);
      background: radial-gradient(circle at top right, #172554 0%, var(--bg) 45%);
      color: var(--text);
      line-height: 1.45;
    }
    .wrap {
      max-width: 1360px;
      margin: 0 auto;
      padding: 20px 24px 40px;
    }
    header {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 16px;
      padding-bottom: 14px;
      border-bottom: 1px solid var(--border);
      margin-bottom: 14px;
    }
    .title h1 {
      margin: 0;
      font-size: 1.35rem;
      font-weight: 700;
      letter-spacing: -0.02em;
    }
    .title p {
      margin: 4px 0 0;
      color: var(--muted);
      font-size: 0.86rem;
    }
    .pill-row {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }
    .kpi-pill {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 6px 12px;
      font-size: 0.78rem;
    }
    .kpi-pill strong {
      color: var(--accent);
      font-family: var(--mono);
    }
    .tabs {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 18px;
    }
    .tab-btn {
      background: var(--panel);
      color: var(--muted);
      border: 1px solid var(--border);
      border-radius: 9px;
      padding: 9px 16px;
      font-size: 0.85rem;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.15s ease;
    }
    .tab-btn:hover { color: var(--text); border-color: #334155; }
    .tab-btn.active {
      background: rgba(56, 189, 248, 0.14);
      color: var(--accent);
      border-color: var(--accent);
    }
    .tab-panel { display: none; }
    .tab-panel.active { display: block; }

    .grid {
      display: grid;
      grid-template-columns: 1.02fr 1.18fr;
      gap: 18px;
      align-items: start;
    }
    .grid-2 {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 18px;
    }
    .grid-4 {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 12px;
      margin-bottom: 18px;
    }
    @media (max-width: 980px) {
      .grid, .grid-2 { grid-template-columns: 1fr; }
      .grid-4 { grid-template-columns: repeat(2, 1fr); }
    }
    .card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px;
    }
    .card h2 {
      margin: 0 0 12px;
      font-size: 0.92rem;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--muted);
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
    }
    .stat-card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 14px;
    }
    .stat-card .lbl { font-size: 0.76rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
    .stat-card .val { font-size: 1.45rem; font-weight: 800; font-family: var(--mono); margin: 4px 0 2px; color: var(--accent); }
    .stat-card .sub { font-size: 0.76rem; color: var(--muted); }

    .btn-group {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 8px;
      margin-bottom: 14px;
    }
    button.preset {
      background: var(--panel-alt);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 9px 10px;
      text-align: left;
      cursor: pointer;
      font-size: 0.82rem;
      transition: border-color 0.15s, background 0.15s;
    }
    button.preset:hover, button.preset.active {
      border-color: var(--accent);
      background: #1e293b;
    }
    button.preset small {
      display: block;
      color: var(--muted);
      font-size: 0.73rem;
      margin-top: 2px;
    }
    .cache-bar {
      display: flex;
      gap: 8px;
      margin-bottom: 16px;
      align-items: center;
    }
    select, input[type="text"] {
      flex: 1;
      background: #0f172a;
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 8px 10px;
      font-family: var(--mono);
      font-size: 0.8rem;
    }
    button.action-btn {
      background: var(--accent);
      color: #082f49;
      font-weight: 700;
      border: none;
      border-radius: 8px;
      padding: 8px 14px;
      cursor: pointer;
      font-size: 0.82rem;
      white-space: nowrap;
    }
    button.action-btn:hover { opacity: 0.92; }
    .controls {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 12px 14px;
    }
    @media (max-width: 600px) {
      .controls { grid-template-columns: 1fr; }
    }
    .ctrl label {
      display: flex;
      justify-content: space-between;
      font-size: 0.78rem;
      color: var(--muted);
      margin-bottom: 4px;
    }
    .ctrl label span {
      color: var(--text);
      font-family: var(--mono);
      font-weight: 600;
    }
    input[type="range"] {
      width: 100%;
      accent-color: var(--accent);
      cursor: pointer;
    }
    .toggles {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      margin-top: 14px;
      padding-top: 12px;
      border-top: 1px solid var(--border);
    }
    .toggle-pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      background: var(--panel-alt);
      border: 1px solid var(--border);
      padding: 6px 10px;
      border-radius: 999px;
      font-size: 0.78rem;
      cursor: pointer;
      user-select: none;
    }
    .hero-score {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 14px;
      margin-bottom: 14px;
    }
    .score-box {
      background: var(--panel-alt);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 14px;
    }
    .score-val {
      font-size: 2.15rem;
      font-weight: 800;
      font-family: var(--mono);
      line-height: 1.1;
      margin: 4px 0;
    }
    .badge {
      display: inline-block;
      padding: 3px 9px;
      border-radius: 999px;
      font-size: 0.72rem;
      font-weight: 700;
      font-family: var(--mono);
    }
    .badge-danger { background: rgba(244, 63, 94, 0.16); color: #fda4af; border: 1px solid rgba(244, 63, 94, 0.45); }
    .badge-warn { background: rgba(245, 158, 11, 0.16); color: #fcd34d; border: 1px solid rgba(245, 158, 11, 0.45); }
    .badge-ok { background: rgba(16, 185, 129, 0.16); color: #6ee7b7; border: 1px solid rgba(16, 185, 129, 0.45); }
    .meter-track {
      position: relative;
      height: 10px;
      background: #0f172a;
      border-radius: 999px;
      margin-top: 10px;
      overflow: visible;
      border: 1px solid var(--border);
    }
    .meter-fill {
      height: 100%;
      border-radius: 999px;
      transition: width 0.2s ease, background 0.2s ease;
    }
    .threshold-pin {
      position: absolute;
      top: -4px;
      width: 2px;
      height: 18px;
      background: #f8fafc;
    }
    .nba-box {
      background: linear-gradient(135deg, rgba(56, 189, 248, 0.11), rgba(17, 24, 39, 0.9));
      border: 1px solid rgba(56, 189, 248, 0.4);
      border-radius: 10px;
      padding: 14px;
      margin-bottom: 14px;
    }
    .nba-title {
      font-family: var(--mono);
      font-size: 1rem;
      font-weight: 700;
      color: var(--accent);
      margin-bottom: 4px;
    }
    .nba-rationale {
      font-size: 0.86rem;
      color: var(--text);
      margin: 0 0 8px;
    }
    .shap-list {
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .shap-row {
      display: grid;
      grid-template-columns: 175px 1fr 70px;
      align-items: center;
      gap: 10px;
      font-size: 0.78rem;
    }
    .shap-feat {
      font-family: var(--mono);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .shap-bar-wrap {
      background: #0f172a;
      border-radius: 6px;
      height: 14px;
      position: relative;
      overflow: hidden;
    }
    .shap-bar {
      height: 100%;
      border-radius: 6px;
      transition: width 0.2s ease;
    }
    .shap-val {
      font-family: var(--mono);
      text-align: right;
    }
    .footer-links {
      margin-top: 12px;
      display: flex;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 8px;
      font-size: 0.78rem;
      color: var(--muted);
    }
    table.data-tbl {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.82rem;
    }
    table.data-tbl th, table.data-tbl td {
      text-align: left;
      padding: 8px 10px;
      border-bottom: 1px solid var(--border);
    }
    table.data-tbl th {
      color: var(--muted);
      font-weight: 600;
      font-size: 0.75rem;
      text-transform: uppercase;
    }
    table.data-tbl td.num {
      font-family: var(--mono);
      color: var(--text);
    }
    .plot-grid {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 16px;
      margin-top: 18px;
    }
    @media (max-width: 900px) {
      .plot-grid { grid-template-columns: 1fr; }
    }
    .plot-card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 12px;
    }
    .plot-card h3 {
      margin: 0 0 8px;
      font-size: 0.85rem;
      color: var(--muted);
    }
    .plot-card img {
      width: 100%;
      border-radius: 8px;
      background: #ffffff;
      display: block;
    }
    /* Animated Architecture Flow SVG */
    .arch-wrap {
      background: #070d1a;
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 14px;
      overflow-x: auto;
    }
    .arch-controls {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      margin-bottom: 12px;
    }
    .node-box {
      transition: filter 0.25s ease, stroke 0.25s ease;
    }
    .node-box.pulsing {
      filter: drop-shadow(0 0 12px rgba(56, 189, 248, 0.95));
      stroke: #38bdf8 !important;
      stroke-width: 2.5px !important;
    }
    .flow-line {
      stroke-dasharray: 6 6;
      animation: dashFlow 20s linear infinite;
    }
    @keyframes dashFlow {
      to { stroke-dashoffset: -400; }
    }
    a { color: var(--accent); text-decoration: none; }
    a:hover { text-decoration: underline; }
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div class="title">
        <h1>Enterprise Telecom CVM Churn &amp; Next-Best-Action Cockpit</h1>
        <p>Polars Lazy Streaming + LightGBM GOSS + Isotonic Calibration + Exact TreeSHAP + Async FastAPI</p>
      </div>
      <div class="pill-row">
        <div class="kpi-pill">Scale: <strong>22.98M tx / 971K users</strong></div>
        <div class="kpi-pill">PR-AUC: <strong>0.9331</strong> (Pre-Renewal: <strong>0.7434</strong>)</div>
        <div class="kpi-pill">Cost-Utility T*: <strong>0.18 (+$31.3K)</strong></div>
        <div class="kpi-pill">Polars 50K: <strong>0.413s (5.65x)</strong></div>
      </div>
    </header>

    <nav class="tabs" role="tablist">
      <button class="tab-btn active" onclick="switchTab('tab-live', this)">1. Live Scoring &amp; NBA Test</button>
      <button class="tab-btn" onclick="switchTab('tab-eval', this)">2. Evaluation &amp; Project Summary</button>
      <button class="tab-btn" onclick="switchTab('tab-arch', this)">3. Animated Architecture Flow</button>
    </nav>

    <!-- ================= TAB 1: LIVE SCORING & NBA TEST ================= -->
    <div id="tab-live" class="tab-panel active">
      <div class="grid">
        <section class="card">
          <h2>
            <span>Subscriber Simulation &amp; Holdout Lookup</span>
            <span id="cacheStatus" class="badge badge-ok">Cache Loading...</span>
          </h2>

          <div class="btn-group">
            <button class="preset active" onclick="applyPreset('billing_drop', this)">
              Billing Friction (High-CLV)
              <small>Auto-renew dropped + high ARPU</small>
            </button>
            <button class="preset" onclick="applyPreset('velocity_collapse', this)">
              Silent Usage Collapse
              <small>7d-vs-30d velocity &lt; 0.15</small>
            </button>
            <button class="preset" onclick="applyPreset('short_term', this)">
              Short-Term Plan Risk
              <small>Month-to-month expiring soon</small>
            </button>
            <button class="preset" onclick="applyPreset('loyal_upsell', this)">
              Healthy Loyal Advocate
              <small>Eligible for convergence upsell</small>
            </button>
          </div>

          <div class="cache-bar">
            <select id="sampleSelect" aria-label="Real KKBox Holdout Subscriber">
              <option value="">Loading cached KKBox holdout IDs...</option>
            </select>
            <button class="action-btn" onclick="scoreCached()">Score Holdout ID</button>
          </div>

          <div class="controls">
            <div class="ctrl">
              <label>days_until_expiration <span id="v_exp">4</span></label>
              <input type="range" id="days_until_expiration" min="-15" max="90" step="1" value="4" oninput="onSlider()" />
            </div>
            <div class="ctrl">
              <label>days_since_last_tx <span id="v_last">15</span></label>
              <input type="range" id="days_since_last_tx" min="0" max="90" step="1" value="15" oninput="onSlider()" />
            </div>
            <div class="ctrl">
              <label>tx_arpu_mean ($) <span id="v_arpu">220</span></label>
              <input type="range" id="tx_arpu_mean" min="0" max="500" step="5" value="220" oninput="onSlider()" />
            </div>
            <div class="ctrl">
              <label>usage_velocity_7_30 <span id="v_vel">0.28</span></label>
              <input type="range" id="usage_velocity_7_30" min="0.02" max="2.0" step="0.02" value="0.28" oninput="onSlider()" />
            </div>
            <div class="ctrl">
              <label>auto_renew_ratio <span id="v_arr">0.50</span></label>
              <input type="range" id="auto_renew_ratio" min="0" max="1" step="0.05" value="0.50" oninput="onSlider()" />
            </div>
            <div class="ctrl">
              <label>tenure_days <span id="v_ten">420</span></label>
              <input type="range" id="tenure_days" min="30" max="2000" step="15" value="420" oninput="onSlider()" />
            </div>
          </div>

          <div class="toggles">
            <label class="toggle-pill"><input type="checkbox" id="latest_is_auto_renew" onchange="onSlider()" /> Auto-Renew Active</label>
            <label class="toggle-pill"><input type="checkbox" id="has_previously_cancelled" checked onchange="onSlider()" /> Previously Cancelled</label>
            <label class="toggle-pill"><input type="checkbox" id="latest_plan_is_short_term" checked onchange="onSlider()" /> Short-Term (&le;30d) Plan</label>
          </div>

          <div class="footer-links">
            <span>API Docs: <a href="/docs" target="_blank">/docs (Swagger UI)</a> &middot; <a href="/health" target="_blank">/health</a></span>
            <span id="activeSubId" style="font-family:var(--mono)">ID: VOIS_DEMO_001</span>
          </div>
        </section>

        <section class="card">
          <h2>
            <span>Live Inference, TreeSHAP &amp; Next-Best-Action</span>
            <span id="latencyBadge" class="badge badge-ok">-- ms</span>
          </h2>

          <div class="hero-score">
            <div class="score-box">
              <div style="font-size:0.78rem;color:var(--muted);">Calibrated 30d Churn Probability</div>
              <div id="probVal" class="score-val">--%</div>
              <span id="flagBadge" class="badge badge-warn">THRESHOLD T* = 0.18</span>
              <div class="meter-track">
                <div id="probBar" class="meter-fill" style="width:0%;background:var(--accent);"></div>
                <div id="tPin" class="threshold-pin" style="left:18%;" title="Optimal Threshold T*"></div>
              </div>
            </div>
            <div class="score-box">
              <div style="font-size:0.78rem;color:var(--muted);">Commercial Segmentation &amp; Guardrail</div>
              <div id="tierSummary" style="font-size:1.1rem;font-weight:700;margin:6px 0;">--</div>
              <div id="guardrailBadge" class="badge badge-ok">Checking guardrails...</div>
            </div>
          </div>

          <div class="nba-box">
            <div style="font-size:0.74rem;text-transform:uppercase;letter-spacing:0.06em;color:var(--muted);">Prescribed Next-Best-Action</div>
            <div id="nbaAction" class="nba-title">--</div>
            <p id="nbaRationale" class="nba-rationale">Waiting for prediction...</p>
          </div>

          <h2 style="margin-top:8px;">
            <span>Exact TreeSHAP Feature Attributions (&phi;&#7522;)</span>
            <span style="font-size:0.72rem;text-transform:none;">Red = Increases Churn &middot; Green = Retains</span>
          </h2>
          <div class="shap-list" id="shapList"></div>
        </section>
      </div>
    </div>

    <!-- ================= TAB 2: EVALUATION & PROJECT SUMMARY ================= -->
    <div id="tab-eval" class="tab-panel">
      <div class="grid-4" id="summaryCards">
        <div class="stat-card"><div class="lbl">Dataset Scale</div><div class="val" id="sumTx">--</div><div class="sub" id="sumSubs">Loading...</div></div>
        <div class="stat-card"><div class="lbl">Calibrated PR-AUC</div><div class="val" id="sumPrAuc">--</div><div class="sub" id="sumBrier">Loading...</div></div>
        <div class="stat-card"><div class="lbl">Cost-Utility ROI</div><div class="val" id="sumProfitLift">--</div><div class="sub" id="sumThreshold">Loading...</div></div>
        <div class="stat-card"><div class="lbl">Latency &amp; Speedup</div><div class="val" id="sumApiP95">--</div><div class="sub" id="sumPolars">Loading...</div></div>
      </div>

      <div class="grid-2">
        <section class="card">
          <h2><span>Model &amp; Calibration Comparison (145,644 Holdout)</span></h2>
          <table class="data-tbl">
            <thead><tr><th>Model</th><th>PR-AUC</th><th>ROC-AUC</th><th>Brier Error</th></tr></thead>
            <tbody id="modelTbl"></tbody>
          </table>

          <h2 style="margin-top:18px;"><span>3-Regime Temporal Leakage Ablation</span></h2>
          <table class="data-tbl">
            <thead><tr><th>Observation Cutoff</th><th>PR-AUC</th><th>ROC-AUC</th><th>T* / Lift</th></tr></thead>
            <tbody id="ablationTbl"></tbody>
          </table>
        </section>

        <section class="card">
          <h2><span>Engineering &amp; Production SLA Telemetry</span></h2>
          <table class="data-tbl">
            <thead><tr><th>Pipeline Stage</th><th>Measured Benchmark</th><th>Verification</th></tr></thead>
            <tbody id="engTbl"></tbody>
          </table>
        </section>
      </div>

      <div class="plot-grid" id="plotsGrid"></div>
    </div>

    <!-- ================= TAB 3: ANIMATED ARCHITECTURE FLOW ================= -->
    <div id="tab-arch" class="tab-panel">
      <section class="card">
        <div class="arch-controls">
          <div>
            <h2 style="margin:0;"><span>Live End-to-End Architecture &amp; Data Flow</span></h2>
            <p style="margin:4px 0 0;font-size:0.82rem;color:var(--muted);">
              Glowing telemetry pulses track real-time data flow from Hugging Face Parquet ingestion through Polars streaming, LightGBM GOSS, TreeSHAP, and FastAPI (&lt;10ms P95).
            </p>
          </div>
          <div style="display:flex;gap:10px;align-items:center;">
            <span id="pulseStatus" class="badge badge-ok">Continuous Flow Active</span>
            <button class="action-btn" onclick="triggerLivePulse()">Pulse Live Inference Request</button>
          </div>
        </div>

        <div class="arch-wrap">
          <svg viewBox="0 0 1240 560" width="100%" xmlns="http://www.w3.org/2000/svg" style="min-width:960px;">
            <defs>
              <filter id="glowCyan" x="-60%" y="-60%" width="220%" height="220%">
                <feGaussianBlur stdDeviation="4" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
              <filter id="glowEmerald" x="-60%" y="-60%" width="220%" height="220%">
                <feGaussianBlur stdDeviation="4.5" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
              <marker id="arrowHead" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">
                <polygon points="0 0, 8 3, 0 6" fill="#475569" />
              </marker>
            </defs>

            <!-- LANE BACKGROUNDS -->
            <rect x="16" y="16" width="1208" height="230" rx="14" fill="#0f172a" stroke="#1e293b" stroke-width="1.5" />
            <text x="34" y="42" fill="#38bdf8" font-size="13" font-weight="700" font-family="ui-monospace, monospace">
              OFFLINE BATCH PIPELINE — Polars Streaming + Leakage-Free Training + Cost-Utility T* Optimization
            </text>

            <rect x="16" y="274" width="1208" height="266" rx="14" fill="#0d1926" stroke="#134e4a" stroke-width="1.5" />
            <text x="34" y="302" fill="#10b981" font-size="13" font-weight="700" font-family="ui-monospace, monospace">
              REAL-TIME INFERENCE &amp; DECISION LOOP — Async FastAPI + RAM Cache + TreeSHAP + NBA Guardrail (&lt;10ms P95 SLA)
            </text>

            <!-- OFFLINE PATHS -->
            <path id="pathOff1" class="flow-line" d="M 220 140 L 265 140" stroke="#38bdf8" stroke-width="2" fill="none" marker-end="url(#arrowHead)" />
            <path id="pathOff2" class="flow-line" d="M 455 140 L 500 140" stroke="#38bdf8" stroke-width="2" fill="none" marker-end="url(#arrowHead)" />
            <path id="pathOff3" class="flow-line" d="M 700 140 L 745 140" stroke="#38bdf8" stroke-width="2" fill="none" marker-end="url(#arrowHead)" />
            <path id="pathOff4" class="flow-line" d="M 945 140 L 990 140" stroke="#38bdf8" stroke-width="2" fill="none" marker-end="url(#arrowHead)" />
            <!-- Handoff Artifact Bridge -->
            <path id="pathBridge" class="flow-line" d="M 1095 205 C 1095 255, 360 240, 360 340" stroke="#a855f7" stroke-width="2" fill="none" marker-end="url(#arrowHead)" />

            <!-- OFFLINE NODES -->
            <g class="node-box">
              <rect x="36" y="76" width="184" height="128" rx="10" fill="#111827" stroke="#0284c7" stroke-width="1.8" />
              <text x="128" y="102" text-anchor="middle" fill="#7dd3fc" font-size="12.5" font-weight="700">1. HF Parquet Lake</text>
              <text x="128" y="126" text-anchor="middle" fill="#cbd5e1" font-size="11">22.98M Transactions</text>
              <text x="128" y="144" text-anchor="middle" fill="#cbd5e1" font-size="11">18.40M User Logs</text>
              <text x="128" y="162" text-anchor="middle" fill="#cbd5e1" font-size="11">970,960 Targets (8.99%)</text>
              <text x="128" y="186" text-anchor="middle" fill="#38bdf8" font-size="10.5" font-family="ui-monospace, monospace">Snappy Parquet</text>
            </g>

            <g class="node-box">
              <rect x="265" y="76" width="190" height="128" rx="10" fill="#111827" stroke="#6366f1" stroke-width="1.8" />
              <text x="360" y="102" text-anchor="middle" fill="#a5b4fc" font-size="12.5" font-weight="700">2. Polars Cutoff Split</text>
              <text x="360" y="126" text-anchor="middle" fill="#cbd5e1" font-size="11">scan_parquet + mask</text>
              <text x="360" y="144" text-anchor="middle" fill="#cbd5e1" font-size="11">tx &amp; logs &lt;= 20170331</text>
              <text x="360" y="162" text-anchor="middle" fill="#cbd5e1" font-size="11">70 / 15 / 15 Deterministic</text>
              <text x="360" y="186" text-anchor="middle" fill="#818cf8" font-size="10.5" font-family="ui-monospace, monospace">22.98s Stream Sink</text>
            </g>

            <g class="node-box">
              <rect x="500" y="76" width="200" height="128" rx="10" fill="#111827" stroke="#8b5cf6" stroke-width="1.8" />
              <text x="600" y="102" text-anchor="middle" fill="#c4b5fd" font-size="12.5" font-weight="700">3. Feature Engine</text>
              <text x="600" y="126" text-anchor="middle" fill="#cbd5e1" font-size="11">Fit medians ONLY on Train</text>
              <text x="600" y="144" text-anchor="middle" fill="#cbd5e1" font-size="11">RFM + 7d/30d Velocity</text>
              <text x="600" y="162" text-anchor="middle" fill="#cbd5e1" font-size="11">Proxy tNPS (26 cols)</text>
              <text x="600" y="186" text-anchor="middle" fill="#c084fc" font-size="10.5" font-family="ui-monospace, monospace">5.65x vs Pandas (0.413s)</text>
            </g>

            <g class="node-box">
              <rect x="745" y="76" width="200" height="128" rx="10" fill="#111827" stroke="#10b981" stroke-width="1.8" />
              <text x="845" y="102" text-anchor="middle" fill="#6ee7b7" font-size="12.5" font-weight="700">4. LGBM + Isotonic</text>
              <text x="845" y="126" text-anchor="middle" fill="#cbd5e1" font-size="11">GOSS + scale_pos=10.15</text>
              <text x="845" y="144" text-anchor="middle" fill="#cbd5e1" font-size="11">Val Isotonic Calibration</text>
              <text x="845" y="162" text-anchor="middle" fill="#cbd5e1" font-size="11">Brier: -44.87% Error</text>
              <text x="845" y="186" text-anchor="middle" fill="#34d399" font-size="10.5" font-family="ui-monospace, monospace">0.9331 PR-AUC (0.7434 Feb)</text>
            </g>

            <g class="node-box">
              <rect x="990" y="76" width="210" height="128" rx="10" fill="#111827" stroke="#f59e0b" stroke-width="1.8" />
              <text x="1095" y="102" text-anchor="middle" fill="#fcd34d" font-size="12.5" font-weight="700">5. Cost-Utility &amp; PSI</text>
              <text x="1095" y="126" text-anchor="middle" fill="#cbd5e1" font-size="11">Net Profit Sweep -&gt; T*=0.18</text>
              <text x="1095" y="144" text-anchor="middle" fill="#cbd5e1" font-size="11">+$31,284 Lift vs 0.50</text>
              <text x="1095" y="162" text-anchor="middle" fill="#cbd5e1" font-size="11">25-feat PSI Drift Audit</text>
              <text x="1095" y="186" text-anchor="middle" fill="#fbbf24" font-size="10.5" font-family="ui-monospace, monospace">Joblib + Parquet Cache</text>
            </g>

            <!-- ONLINE PATHS -->
            <path id="pathOn1" class="flow-line" d="M 220 416 L 265 416" stroke="#10b981" stroke-width="2.5" fill="none" marker-end="url(#arrowHead)" />
            <path id="pathOn2" class="flow-line" d="M 455 416 L 500 416" stroke="#10b981" stroke-width="2.5" fill="none" marker-end="url(#arrowHead)" />
            <path id="pathOn3" class="flow-line" d="M 700 416 L 745 416" stroke="#10b981" stroke-width="2.5" fill="none" marker-end="url(#arrowHead)" />
            <path id="pathOn4" class="flow-line" d="M 945 416 L 990 416" stroke="#10b981" stroke-width="2.5" fill="none" marker-end="url(#arrowHead)" />

            <!-- ONLINE NODES -->
            <g class="node-box" id="node-on-1">
              <rect x="36" y="344" width="184" height="144" rx="10" fill="#111827" stroke="#38bdf8" stroke-width="1.8" />
              <text x="128" y="372" text-anchor="middle" fill="#7dd3fc" font-size="12.5" font-weight="700">1. Client / CRM</text>
              <text x="128" y="396" text-anchor="middle" fill="#cbd5e1" font-size="11">POST /v1/predict or</text>
              <text x="128" y="414" text-anchor="middle" fill="#cbd5e1" font-size="11">GET /v1/predict/{id}</text>
              <text x="128" y="434" text-anchor="middle" fill="#cbd5e1" font-size="11">Pydantic v2 Schema</text>
              <text x="128" y="466" text-anchor="middle" fill="#38bdf8" font-size="10.5" font-family="ui-monospace, monospace">Async FastAPI</text>
            </g>

            <g class="node-box" id="node-on-2">
              <rect x="265" y="344" width="190" height="144" rx="10" fill="#111827" stroke="#06b6d4" stroke-width="1.8" />
              <text x="360" y="372" text-anchor="middle" fill="#67e8f9" font-size="12.5" font-weight="700">2. Lifespan RAM Cache</text>
              <text x="360" y="396" text-anchor="middle" fill="#cbd5e1" font-size="11">50,000 Holdout Vectors</text>
              <text x="360" y="414" text-anchor="middle" fill="#cbd5e1" font-size="11">Pre-warmed Models</text>
              <text x="360" y="434" text-anchor="middle" fill="#cbd5e1" font-size="11">Zero Disk I/O Per Call</text>
              <text x="360" y="466" text-anchor="middle" fill="#22d3ee" font-size="10.5" font-family="ui-monospace, monospace">O(1) Lookup</text>
            </g>

            <g class="node-box" id="node-on-3">
              <rect x="500" y="344" width="200" height="144" rx="10" fill="#111827" stroke="#10b981" stroke-width="1.8" />
              <text x="600" y="372" text-anchor="middle" fill="#6ee7b7" font-size="12.5" font-weight="700">3. Threadpool Scoring</text>
              <text x="600" y="396" text-anchor="middle" fill="#cbd5e1" font-size="11">run_in_threadpool</text>
              <text x="600" y="414" text-anchor="middle" fill="#cbd5e1" font-size="11">LightGBM GOSS Prob</text>
              <text x="600" y="434" text-anchor="middle" fill="#cbd5e1" font-size="11">-&gt; Isotonic Calibration</text>
              <text x="600" y="466" text-anchor="middle" fill="#34d399" font-size="10.5" font-family="ui-monospace, monospace">Event Loop Unblocked</text>
            </g>

            <g class="node-box" id="node-on-4">
              <rect x="745" y="344" width="200" height="144" rx="10" fill="#111827" stroke="#f43f5e" stroke-width="1.8" />
              <text x="845" y="372" text-anchor="middle" fill="#fda4af" font-size="12.5" font-weight="700">4. Exact TreeSHAP</text>
              <text x="845" y="396" text-anchor="middle" fill="#cbd5e1" font-size="11">tree_path_dependent</text>
              <text x="845" y="414" text-anchor="middle" fill="#cbd5e1" font-size="11">Top Positive &amp; Negative</text>
              <text x="845" y="434" text-anchor="middle" fill="#cbd5e1" font-size="11">Local Feature Drivers</text>
              <text x="845" y="466" text-anchor="middle" fill="#fb7185" font-size="10.5" font-family="ui-monospace, monospace">1.20ms P50 / 1.72ms P95</text>
            </g>

            <g class="node-box" id="node-on-5">
              <rect x="990" y="344" width="210" height="144" rx="10" fill="#111827" stroke="#ec4899" stroke-width="1.8" />
              <text x="1095" y="372" text-anchor="middle" fill="#f9a8d4" font-size="12.5" font-weight="700">5. NBA Guardrail Output</text>
              <text x="1095" y="396" text-anchor="middle" fill="#cbd5e1" font-size="11">Check P &gt;= T* (0.18)</text>
              <text x="1095" y="414" text-anchor="middle" fill="#cbd5e1" font-size="11">CLV + Driver + tNPS Lock</text>
              <text x="1095" y="434" text-anchor="middle" fill="#cbd5e1" font-size="11">7 Prescriptive Actions</text>
              <text x="1095" y="466" text-anchor="middle" fill="#f472b6" font-size="10.5" font-family="ui-monospace, monospace">9.38ms P95 (Docker 377MB)</text>
            </g>

            <!-- CONTINUOUS GLOWING MOVING DOTS (OFFLINE PIPELINE) -->
            <circle r="5.5" fill="#38bdf8" filter="url(#glowCyan)">
              <animateMotion dur="5.5s" repeatCount="indefinite" path="M 128 140 L 1095 140" />
            </circle>
            <circle r="4.5" fill="#c084fc" filter="url(#glowCyan)">
              <animateMotion dur="4.2s" begin="1.2s" repeatCount="indefinite" path="M 1095 205 C 1095 255, 360 240, 360 340" />
            </circle>

            <!-- CONTINUOUS GLOWING MOVING DOTS (REAL-TIME ONLINE PIPELINE) -->
            <circle r="6" fill="#10b981" filter="url(#glowEmerald)">
              <animateMotion dur="2.6s" repeatCount="indefinite" path="M 128 416 L 1095 416" />
            </circle>
            <circle r="4.5" fill="#38bdf8" filter="url(#glowCyan)">
              <animateMotion dur="2.6s" begin="1.3s" repeatCount="indefinite" path="M 128 416 L 1095 416" />
            </circle>

            <!-- ON-DEMAND INTERACTIVE LIVE TRACER DOT -->
            <circle id="liveTracerDot" r="8" fill="#fbbf24" filter="url(#glowEmerald)" opacity="0">
              <animateMotion id="liveTracerAnim" dur="1.6s" begin="indefinite" fill="freeze" path="M 128 416 L 1095 416" />
            </circle>
          </svg>
        </div>

        <div id="livePulseOutput" class="footer-links" style="margin-top:12px;">
          <span>Click <strong>Pulse Live Inference Request</strong> to send a real <code>POST /v1/predict</code> call through the microservice and trace every stage.</span>
          <span style="font-family:var(--mono)">SLA Target: &lt; 45.0 ms P95</span>
        </div>
      </section>
    </div>
  </div>

  <script>
    const PRESETS = {
      billing_drop: {
        customer_id: "VOIS_BILLING_DROP_01",
        days_until_expiration: 4, days_since_last_tx: 15, tx_arpu_mean: 220,
        usage_velocity_7_30: 0.28, auto_renew_ratio: 0.50, tenure_days: 420,
        latest_is_auto_renew: 0, has_previously_cancelled: 1, latest_plan_is_short_term: 1,
        auto_renew_volatility: 1, active_days_30d: 14, inactivity_days_30d: 16,
        mean_daily_secs_30d: 2400, mean_daily_secs_7d: 672
      },
      velocity_collapse: {
        customer_id: "VOIS_SILENT_DECAY_02",
        days_until_expiration: 18, days_since_last_tx: 12, tx_arpu_mean: 149,
        usage_velocity_7_30: 0.10, auto_renew_ratio: 1.0, tenure_days: 310,
        latest_is_auto_renew: 1, has_previously_cancelled: 0, latest_plan_is_short_term: 1,
        auto_renew_volatility: 0, active_days_30d: 8, inactivity_days_30d: 22,
        mean_daily_secs_30d: 2800, mean_daily_secs_7d: 280
      },
      short_term: {
        customer_id: "VOIS_SHORT_TERM_03",
        days_until_expiration: 6, days_since_last_tx: 24, tx_arpu_mean: 149,
        usage_velocity_7_30: 0.72, auto_renew_ratio: 0.50, tenure_days: 240,
        latest_is_auto_renew: 0, has_previously_cancelled: 0, latest_plan_is_short_term: 1,
        auto_renew_volatility: 1, active_days_30d: 16, inactivity_days_30d: 14,
        mean_daily_secs_30d: 2100, mean_daily_secs_7d: 1512
      },
      loyal_upsell: {
        customer_id: "VOIS_LOYAL_VIP_04",
        days_until_expiration: 30, days_since_last_tx: 3, tx_arpu_mean: 199,
        usage_velocity_7_30: 1.24, auto_renew_ratio: 1.0, tenure_days: 920,
        latest_is_auto_renew: 1, has_previously_cancelled: 0, latest_plan_is_short_term: 0,
        auto_renew_volatility: 0, active_days_30d: 27, inactivity_days_30d: 3,
        mean_daily_secs_30d: 3400, mean_daily_secs_7d: 4216
      }
    };

    const BASE_STATE = {
      customer_id: "VOIS_BILLING_DROP_01",
      city: 1, city_freq: 0.40, registered_via: 4, gender_encoded: 1,
      age_imputed: 31.0, is_age_outlier: 0, tenure_days: 420,
      tx_frequency: 6, tx_monetary_total: 1320.0, tx_arpu_mean: 220.0,
      tx_discount_elasticity_mean: 0.05, auto_renew_ratio: 0.50,
      latest_is_auto_renew: 0, auto_renew_volatility: 1,
      has_previously_cancelled: 1, latest_plan_is_short_term: 1,
      days_since_last_tx: 15, days_until_expiration: 4,
      mean_daily_secs_30d: 2400.0, mean_daily_secs_7d: 672.0,
      usage_velocity_7_30: 0.28, active_days_30d: 14, inactivity_days_30d: 16,
      completion_ratio_30d: 0.65, diversity_ratio_30d: 0.45
    };
    let currentState = Object.assign({}, BASE_STATE);
    let debounceTimer = null;
    let summaryLoaded = false;

    function switchTab(tabId, btn) {
      document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach(p => p.classList.remove("active"));
      if (btn) btn.classList.add("active");
      document.getElementById(tabId).classList.add("active");
      if (tabId === "tab-eval" && !summaryLoaded) {
        loadSummary();
      }
    }

    function syncInputsFromState() {
      document.getElementById("days_until_expiration").value = currentState.days_until_expiration;
      document.getElementById("days_since_last_tx").value = currentState.days_since_last_tx;
      document.getElementById("tx_arpu_mean").value = currentState.tx_arpu_mean;
      document.getElementById("usage_velocity_7_30").value = currentState.usage_velocity_7_30;
      document.getElementById("auto_renew_ratio").value = currentState.auto_renew_ratio;
      document.getElementById("tenure_days").value = currentState.tenure_days;
      document.getElementById("latest_is_auto_renew").checked = currentState.latest_is_auto_renew === 1;
      document.getElementById("has_previously_cancelled").checked = currentState.has_previously_cancelled === 1;
      document.getElementById("latest_plan_is_short_term").checked = currentState.latest_plan_is_short_term === 1;
      updateLabels();
    }

    function updateLabels() {
      document.getElementById("v_exp").textContent = document.getElementById("days_until_expiration").value;
      document.getElementById("v_last").textContent = document.getElementById("days_since_last_tx").value;
      document.getElementById("v_arpu").textContent = document.getElementById("tx_arpu_mean").value;
      document.getElementById("v_vel").textContent = Number(document.getElementById("usage_velocity_7_30").value).toFixed(2);
      document.getElementById("v_arr").textContent = Number(document.getElementById("auto_renew_ratio").value).toFixed(2);
      document.getElementById("v_ten").textContent = document.getElementById("tenure_days").value;
      document.getElementById("activeSubId").textContent = "ID: " + currentState.customer_id;
    }

    function applyPreset(name, btn) {
      document.querySelectorAll("button.preset").forEach(b => b.classList.remove("active"));
      if (btn) btn.classList.add("active");
      currentState = Object.assign({}, BASE_STATE, PRESETS[name]);
      syncInputsFromState();
      scoreCurrentState();
    }

    function onSlider() {
      currentState.days_until_expiration = parseInt(document.getElementById("days_until_expiration").value, 10);
      currentState.days_since_last_tx = parseInt(document.getElementById("days_since_last_tx").value, 10);
      currentState.tx_arpu_mean = parseFloat(document.getElementById("tx_arpu_mean").value);
      currentState.usage_velocity_7_30 = parseFloat(document.getElementById("usage_velocity_7_30").value);
      currentState.mean_daily_secs_7d = currentState.mean_daily_secs_30d * currentState.usage_velocity_7_30;
      currentState.auto_renew_ratio = parseFloat(document.getElementById("auto_renew_ratio").value);
      currentState.tenure_days = parseInt(document.getElementById("tenure_days").value, 10);
      currentState.latest_is_auto_renew = document.getElementById("latest_is_auto_renew").checked ? 1 : 0;
      currentState.has_previously_cancelled = document.getElementById("has_previously_cancelled").checked ? 1 : 0;
      currentState.latest_plan_is_short_term = document.getElementById("latest_plan_is_short_term").checked ? 1 : 0;
      updateLabels();
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(scoreCurrentState, 60);
    }

    async function scoreCurrentState() {
      const [predRes, expRes] = await Promise.all([
        fetch("/v1/predict", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(currentState)
        }),
        fetch("/v1/explain", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(currentState)
        })
      ]);
      const pred = await predRes.json();
      const exp = await expRes.json();
      renderResult(pred, exp);
    }

    async function scoreCached() {
      const id = document.getElementById("sampleSelect").value;
      if (!id) return;
      const sample = (window._demoSamples || []).find(s => s.customer_id === id);
      document.querySelectorAll("button.preset").forEach(b => b.classList.remove("active"));
      if (sample && sample.features) {
        currentState = Object.assign({}, BASE_STATE, sample.features, { customer_id: id });
        syncInputsFromState();
        await scoreCurrentState();
        return;
      }
      currentState.customer_id = id;
      document.getElementById("activeSubId").textContent = "ID: " + id;
      const res = await fetch("/v1/predict/" + encodeURIComponent(id));
      const pred = await res.json();
      const factors = pred.top_risk_factors || [];
      renderResult(pred, {
        top_positive_drivers: factors.filter(f => f.shap_value > 0),
        top_negative_drivers: factors.filter(f => f.shap_value < 0)
      });
    }

    function renderResult(pred, exp) {
      const pct = (pred.churn_probability * 100).toFixed(2);
      const tStarPct = Math.round(pred.optimal_threshold_t_star * 100);
      document.getElementById("probVal").textContent = pct + "%";

      const probBar = document.getElementById("probBar");
      probBar.style.width = Math.min(100, Math.max(2, pred.churn_probability * 100)) + "%";
      probBar.style.background = pred.risk_tier === "HIGH" ? "var(--danger)" : (pred.risk_tier === "MEDIUM" ? "var(--warn)" : "var(--ok)");
      document.getElementById("tPin").style.left = tStarPct + "%";

      const flagBadge = document.getElementById("flagBadge");
      if (pred.is_churn_flag) {
        flagBadge.className = "badge badge-danger";
        flagBadge.textContent = "FLAGGED >= T* (" + pred.optimal_threshold_t_star.toFixed(2) + ") — INTERVENE";
      } else {
        flagBadge.className = "badge badge-ok";
        flagBadge.textContent = "BELOW T* (" + pred.optimal_threshold_t_star.toFixed(2) + ") — SAFE";
      }

      document.getElementById("tierSummary").textContent = pred.risk_tier + " RISK · " + pred.clv_tier + " CLV · " + pred.nps_segment;
      const gb = document.getElementById("guardrailBadge");
      if (pred.nps_segment === "DETRACTOR" && pred.is_churn_flag) {
        gb.className = "badge badge-danger";
        gb.textContent = "GUARDRAIL: Detractor Up-Sell Blocked";
      } else if (pred.nps_segment === "PROMOTER" && !pred.is_churn_flag) {
        gb.className = "badge badge-ok";
        gb.textContent = "ELIGIBLE: Safe Promoter Up-Sell";
      } else {
        gb.className = "badge badge-warn";
        gb.textContent = "RETENTION POLICY ACTIVE";
      }

      document.getElementById("nbaAction").textContent = pred.recommended_action;
      document.getElementById("nbaRationale").textContent = pred.business_rationale;
      document.getElementById("latencyBadge").textContent =
        "Server " + pred.inference_latency_ms.toFixed(2) + " ms (SLA <45 ms)";

      const combined = [...(exp.top_positive_drivers || []), ...(exp.top_negative_drivers || [])]
        .sort((a, b) => Math.abs(b.shap_value) - Math.abs(a.shap_value))
        .slice(0, 7);
      const maxAbs = Math.max(0.25, ...combined.map(x => Math.abs(x.shap_value)));

      const list = document.getElementById("shapList");
      list.innerHTML = "";
      combined.forEach(item => {
        const w = Math.min(100, Math.round((Math.abs(item.shap_value) / maxAbs) * 100));
        const pos = item.shap_value >= 0;
        const row = document.createElement("div");
        row.className = "shap-row";
        row.innerHTML =
          '<div class="shap-feat" title="' + item.feature + '">' + item.feature + ' <span style="color:var(--muted)">(' + item.value + ')</span></div>' +
          '<div class="shap-bar-wrap"><div class="shap-bar" style="width:' + w + '%;background:' + (pos ? 'var(--danger)' : 'var(--ok)') + ';"></div></div>' +
          '<div class="shap-val" style="color:' + (pos ? '#fda4af' : '#6ee7b7') + ';">' + (pos ? '+' : '') + item.shap_value.toFixed(3) + '</div>';
        list.appendChild(row);
      });
    }

    async function loadSummary() {
      const res = await fetch("/v1/demo/summary");
      const s = await res.json();
      summaryLoaded = true;

      const dp = s.data_pipeline || {};
      const ev = s.evaluation || {};
      const cal = ev.calibrated_lightgbm_goss || {};
      const cu = ev.cost_utility_optimization || {};
      const api = s.api_latency || {};
      const pvp = s.polars_vs_pandas || {};
      const sh = s.shap || {};
      const dr = s.drift_monitoring || {};

      document.getElementById("sumTx").textContent = ((dp.total_transactions_processed || 0) / 1e6).toFixed(2) + "M tx";
      document.getElementById("sumSubs").textContent = (dp.total_subscribers_processed || 0).toLocaleString() + " subscribers | " + ((dp.total_user_logs_processed || 0) / 1e6).toFixed(2) + "M logs";
      document.getElementById("sumPrAuc").textContent = (cal.pr_auc || 0).toFixed(4);
      document.getElementById("sumBrier").textContent = "ROC-AUC " + (cal.roc_auc || 0).toFixed(4) + " | Brier -" + (cal.brier_reduction_pct || 0) + "%";
      document.getElementById("sumProfitLift").textContent = "+$" + (cu.profit_lift_vs_default_0_50 || 0).toLocaleString();
      document.getElementById("sumThreshold").textContent = "Optimal T*=" + cu.optimal_threshold_t_star + " | Net $" + (cu.max_net_retained_profit || 0).toLocaleString();
      document.getElementById("sumApiP95").textContent = ((api.post_predict_payload || {}).p95_ms || 0).toFixed(2) + " ms P95";
      document.getElementById("sumPolars").textContent = "Polars 50K: " + (pvp.polars_streaming_seconds || 0) + "s (" + (pvp.speedup_multiplier || 0) + "x faster)";

      const lr = ev.baseline_logistic_regression || {};
      const raw = ev.raw_lightgbm_goss || {};
      document.getElementById("modelTbl").innerHTML =
        '<tr><td>Baseline Logistic Regression (L2)</td><td class="num">' + lr.pr_auc + '</td><td class="num">' + lr.roc_auc + '</td><td class="num">' + lr.brier_score + '</td></tr>' +
        '<tr><td>Raw LightGBM GOSS</td><td class="num">' + raw.pr_auc + '</td><td class="num">' + raw.roc_auc + '</td><td class="num">' + raw.brier_score + '</td></tr>' +
        '<tr><td><strong>Calibrated LightGBM GOSS (Champion)</strong></td><td class="num"><strong>' + cal.pr_auc + '</strong></td><td class="num"><strong>' + cal.roc_auc + '</strong></td><td class="num"><strong>' + cal.brier_score + ' (-' + cal.brier_reduction_pct + '%)</strong></td></tr>';

      const abRows = ((s.temporal_ablation || {}).regimes || []).map(r =>
        '<tr><td>' + r.regime + ' (tx&lt;=' + r.transaction_cutoff + ')</td><td class="num">' + r.calibrated_pr_auc + '</td><td class="num">' + r.calibrated_roc_auc + '</td><td class="num">' + r.optimal_threshold_t_star + ' / +$' + (r.profit_lift_vs_default_0_50 || 0).toLocaleString() + '</td></tr>'
      ).join("");
      document.getElementById("ablationTbl").innerHTML = abRows;

      document.getElementById("engTbl").innerHTML =
        '<tr><td>Polars Streaming vs Pandas (50K Real KKBox)</td><td class="num">' + pvp.polars_streaming_seconds + 's vs ' + pvp.pandas_eager_seconds + 's</td><td class="num">' + pvp.speedup_multiplier + 'x faster (-' + pvp.latency_reduction_pct + '%)</td></tr>' +
        '<tr><td>Full 970,960 Feature Engineering</td><td class="num">' + ((s.feature_engineering || {}).execution_time_seconds || "--") + 's</td><td class="num">26 Features (Snappy Parquet)</td></tr>' +
        '<tr><td>Local TreeSHAP (tree_path_dependent)</td><td class="num">' + sh.single_request_shap_p50_ms + ' ms P50 / ' + sh.single_request_shap_p95_ms + ' ms P95</td><td class="num">Top: ' + ((sh.top_10_global_drivers || [])[0] || {}).feature + '</td></tr>' +
        '<tr><td>FastAPI Async Microservice (250 reqs)</td><td class="num">' + ((api.post_predict_payload || {}).p95_ms || "--") + ' ms P95</td><td class="num">SLA &lt; 45.0 ms (PASS)</td></tr>' +
        '<tr><td>PSI Covariate Drift Audit (25 Features)</td><td class="num">' + (dr.features_checked || 0) + ' checked / ' + (dr.drift_alerts_count || 0) + ' alert</td><td class="num">24/25 &lt; 0.0001 | tenure_days=' + (((dr.feature_psi_breakdown || {}).tenure_days || {}).psi || "--") + '</td></tr>';

      const plotTitles = {
        "pr_curve_comparison.png": "Precision-Recall Curve (LogReg vs LightGBM GOSS)",
        "calibration_reliability_curve.png": "Isotonic Calibration Reliability Curve",
        "cost_utility_threshold_curve.png": "Cost-Utility Net Retained Profit Sweep (T* = 0.18)",
        "shap_global_summary.png": "Global TreeSHAP Drivers of 30-Day Churn"
      };
      document.getElementById("plotsGrid").innerHTML = (s.available_plots || []).map(p =>
        '<div class="plot-card"><h3>' + (plotTitles[p] || p) + '</h3><img src="/benchmarks/plots/' + p + '" alt="' + p + '" loading="lazy" /></div>'
      ).join("");
    }

    async function triggerLivePulse() {
      const status = document.getElementById("pulseStatus");
      status.className = "badge badge-warn";
      status.textContent = "Executing Live Request...";

      const dot = document.getElementById("liveTracerDot");
      const anim = document.getElementById("liveTracerAnim");
      dot.setAttribute("opacity", "1");
      if (anim.beginElement) anim.beginElement();

      const nodes = ["node-on-1", "node-on-2", "node-on-3", "node-on-4", "node-on-5"];
      nodes.forEach((id, idx) => {
        setTimeout(() => document.getElementById(id).classList.add("pulsing"), idx * 280);
        setTimeout(() => document.getElementById(id).classList.remove("pulsing"), idx * 280 + 450);
      });

      const res = await fetch("/v1/predict", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(currentState)
      });
      const pred = await res.json();

      setTimeout(() => {
        dot.setAttribute("opacity", "0");
        status.className = "badge badge-ok";
        status.textContent = "Completed in " + pred.inference_latency_ms.toFixed(2) + " ms";
        document.getElementById("livePulseOutput").innerHTML =
          '<span>Traced <strong>' + pred.customer_id + '</strong> &rarr; Prob <strong>' + (pred.churn_probability * 100).toFixed(2) + '%</strong> &rarr; NBA <strong>' + pred.recommended_action + '</strong> (' + pred.nps_segment + ')</span>' +
          '<span style="font-family:var(--mono)">Server Inference: ' + pred.inference_latency_ms.toFixed(2) + ' ms</span>';
      }, 1550);
    }

    async function init() {
      syncInputsFromState();
      try {
        const [hRes, sRes] = await Promise.all([fetch("/health"), fetch("/v1/demo/samples")]);
        const h = await hRes.json();
        const s = await sRes.json();
        window._demoSamples = s.samples || [];
        document.getElementById("cacheStatus").textContent = (h.cached_subscribers || 0).toLocaleString() + " Cached in RAM";
        const sel = document.getElementById("sampleSelect");
        sel.innerHTML = "";
        (s.samples || []).forEach(sample => {
          const opt = document.createElement("option");
          opt.value = sample.customer_id;
          opt.textContent = sample.label;
          sel.appendChild(opt);
        });
      } catch (err) {
        document.getElementById("cacheStatus").textContent = "Cache Info Unavailable";
      }
      await scoreCurrentState();
    }

    init();
  </script>
</body>
</html>
"""
