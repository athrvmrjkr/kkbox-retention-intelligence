"""Self-contained interactive Enterprise Telecom CVM Demo Cockpit UI.

Served directly by FastAPI at `/` and `/demo` with zero external CDN dependencies
so live interview screen-shares work seamlessly offline or inside Docker.

Tabs:
    1. Live Scoring & NBA Test: Interactive what-if sliders, real KKBox holdout lookup,
       calibrated probability gauge vs T*, Next-Best-Action card, and TreeSHAP bars.
    2. Evaluation & Summary: Live verified metrics from `/v1/demo/summary` plus all
       4 model diagnostic PNG plots (`/benchmarks/plots/*`).
    3. Animated Architecture Flow: Interactive interview-grade SVG architecture visualizer
       with `getPointAtLength` glowing comet-trail tracer, scenario simulator, step-by-step
       packet telemetry, interview talking points, and clickable component inspector.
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
      --bg: #070a12;
      --card: #0f1624;
      --content: #161f33;
      --border: rgba(148, 163, 184, 0.22);
      --text: #f1f5f9;
      --muted: #94a3b8;
      --primary: #38bdf8;
      --primary-fg: #06131f;
      --secondary: #1e293b;
      --danger: #f43f5e;
      --warn: #f59e0b;
      --ok: #10b981;
      --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, sans-serif;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      background: radial-gradient(circle at top center, #0e172a 0%, var(--bg) 70%);
      color: var(--text);
      font-family: var(--sans);
      line-height: 1.5;
      padding: 20px;
      min-height: 100vh;
    }
    .wrap {
      max-width: 1400px;
      margin: 0 auto;
      display: flex;
      flex-direction: column;
      gap: 16px;
    }
    .panel {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 16px 18px;
    }
    header {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 14px;
    }
    .title h1 { font-size: 20px; font-weight: 700; letter-spacing: -0.02em; }
    .title p { font-size: 12px; color: var(--muted); margin-top: 2px; }
    .pill-row { display: flex; flex-wrap: wrap; gap: 8px; }
    .kpi-pill {
      background: var(--content);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 6px 11px;
      font-size: 12px;
    }
    .kpi-pill strong { color: var(--primary); font-family: var(--mono); }

    .tabs { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 12px; padding-top: 12px; border-top: 1px solid var(--border); }
    .tab-btn {
      background: var(--content);
      color: var(--muted);
      border: 1px solid var(--border);
      border-radius: 9px;
      padding: 8px 15px;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.15s ease;
    }
    .tab-btn:hover { color: var(--text); }
    .tab-btn.active {
      background: var(--primary);
      color: var(--primary-fg);
      border-color: var(--primary);
    }
    .tab-panel { display: none; }
    .tab-panel.active { display: block; }

    .grid {
      display: grid;
      grid-template-columns: 1.02fr 1.18fr;
      gap: 16px;
      align-items: start;
    }
    .grid-2 { display: grid; grid-template-columns: repeat(2, 1fr); gap: 16px; }
    .grid-4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 16px; }
    @media (max-width: 980px) {
      .grid, .grid-2 { grid-template-columns: 1fr; }
      .grid-4 { grid-template-columns: repeat(2, 1fr); }
    }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 18px;
    }
    .card h2 {
      margin: 0 0 12px;
      font-size: 13px;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--muted);
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
    }
    .stat-card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 14px;
    }
    .stat-card .lbl { font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; }
    .stat-card .val { font-size: 22px; font-weight: 800; font-family: var(--mono); margin: 4px 0 2px; color: var(--primary); }
    .stat-card .sub { font-size: 12px; color: var(--muted); }

    /* Tab 1 Controls */
    .btn-group { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; margin-bottom: 14px; }
    button.preset {
      background: var(--content);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 9px 10px;
      text-align: left;
      cursor: pointer;
      font-size: 13px;
      transition: border-color 0.15s, background 0.15s;
    }
    button.preset:hover, button.preset.active { border-color: var(--primary); background: #1e293b; }
    button.preset small { display: block; color: var(--muted); font-size: 11px; margin-top: 2px; }
    .cache-bar { display: flex; gap: 8px; margin-bottom: 14px; align-items: center; }
    select, input[type="text"] {
      background: var(--content);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 7px;
      padding: 6px 10px;
      font-family: var(--mono);
      font-size: 12px;
    }
    .cache-bar select { flex: 1; padding: 8px 10px; }
    .btn {
      padding: 6px 12px;
      border-radius: 8px;
      font-size: 12px;
      font-weight: 600;
      border: 1px solid var(--border);
      background: var(--secondary);
      color: var(--text);
      cursor: pointer;
      transition: opacity 0.15s ease;
    }
    .btn:hover { opacity: 0.9; }
    .btn-primary, button.action-btn {
      background: var(--primary);
      color: var(--primary-fg);
      border: 1px solid var(--primary);
      border-radius: 8px;
      padding: 7px 13px;
      font-size: 12px;
      font-weight: 700;
      cursor: pointer;
      white-space: nowrap;
    }
    button.action-btn:hover { opacity: 0.92; }

    .controls-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px 14px; }
    @media (max-width: 600px) { .controls-grid { grid-template-columns: 1fr; } }
    .ctrl label { display: flex; justify-content: space-between; font-size: 12px; color: var(--muted); margin-bottom: 4px; }
    .ctrl label span { color: var(--text); font-family: var(--mono); font-weight: 600; }
    input[type="range"] { width: 100%; accent-color: var(--primary); cursor: pointer; }
    .toggles { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--border); }
    .toggle-pill {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      background: var(--content);
      border: 1px solid var(--border);
      padding: 5px 10px;
      border-radius: 999px;
      font-size: 12px;
      cursor: pointer;
    }
    .hero-score { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-bottom: 14px; }
    .score-box { background: var(--content); border: 1px solid var(--border); border-radius: 10px; padding: 14px; }
    .score-val { font-size: 32px; font-weight: 800; font-family: var(--mono); line-height: 1.1; margin: 4px 0; }
    .badge { display: inline-block; padding: 3px 9px; border-radius: 999px; font-size: 11px; font-weight: 700; font-family: var(--mono); }
    .badge-danger { background: rgba(244, 63, 94, 0.16); color: #fda4af; border: 1px solid rgba(244, 63, 94, 0.45); }
    .badge-warn { background: rgba(245, 158, 11, 0.16); color: #fcd34d; border: 1px solid rgba(245, 158, 11, 0.45); }
    .badge-ok { background: rgba(16, 185, 129, 0.16); color: #6ee7b7; border: 1px solid rgba(16, 185, 129, 0.45); }
    .meter-track { position: relative; height: 10px; background: #070a12; border-radius: 999px; margin-top: 10px; border: 1px solid var(--border); }
    .meter-fill { height: 100%; border-radius: 999px; transition: width 0.2s ease, background 0.2s ease; }
    .threshold-pin { position: absolute; top: -4px; width: 2px; height: 18px; background: #f8fafc; }
    .nba-box { background: linear-gradient(135deg, rgba(56, 189, 248, 0.12), rgba(15, 22, 36, 0.9)); border: 1px solid rgba(56, 189, 248, 0.4); border-radius: 10px; padding: 14px; margin-bottom: 14px; }
    .nba-title { font-family: var(--mono); font-size: 15px; font-weight: 700; color: var(--primary); margin-bottom: 4px; }
    .nba-rationale { font-size: 13px; color: var(--text); }
    .shap-list { display: flex; flex-direction: column; gap: 8px; }
    .shap-row { display: grid; grid-template-columns: 175px 1fr 70px; align-items: center; gap: 10px; font-size: 12px; }
    .shap-feat { font-family: var(--mono); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .shap-bar-wrap { background: #070a12; border-radius: 6px; height: 14px; overflow: hidden; }
    .shap-bar { height: 100%; border-radius: 6px; transition: width 0.2s ease; }
    .shap-val { font-family: var(--mono); text-align: right; }
    .footer-links { margin-top: 12px; display: flex; justify-content: space-between; flex-wrap: wrap; gap: 8px; font-size: 12px; color: var(--muted); }

    /* Tab 2 Evaluation */
    table.data-tbl { width: 100%; border-collapse: collapse; font-size: 13px; }
    table.data-tbl th, table.data-tbl td { text-align: left; padding: 8px 10px; border-bottom: 1px solid var(--border); }
    table.data-tbl th { color: var(--muted); font-weight: 600; font-size: 11px; text-transform: uppercase; }
    table.data-tbl td.num { font-family: var(--mono); }
    .plot-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 16px; margin-top: 16px; }
    @media (max-width: 900px) { .plot-grid { grid-template-columns: 1fr; } }
    .plot-card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 12px; }
    .plot-card h3 { margin: 0 0 8px; font-size: 13px; color: var(--muted); }
    .plot-card img { width: 100%; border-radius: 8px; background: #ffffff; display: block; }

    /* Tab 3: Sample.html-inspired Live Architecture Flow */
    .arch-header-bar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; }
    .arch-controls { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
    .scenarios { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-top: 12px; padding-top: 12px; border-top: 1px solid var(--border); }
    .scenario-btn {
      padding: 6px 12px;
      border-radius: 9999px;
      font-size: 12px;
      font-weight: 500;
      border: 1px solid var(--border);
      background: var(--content);
      color: var(--muted);
      cursor: pointer;
      transition: all 0.15s ease;
    }
    .scenario-btn:hover { color: var(--text); }
    .scenario-btn.active { background: var(--primary); color: var(--primary-fg); border-color: var(--primary); font-weight: 600; }
    .main-grid { display: grid; grid-template-columns: 1fr; gap: 16px; align-items: start; margin-top: 16px; }
    @media (min-width: 1060px) { .main-grid { grid-template-columns: 2fr 1fr; } }
    .svg-wrap { overflow-x: auto; padding: 10px; }
    .flow-svg { width: 100%; min-width: 780px; height: auto; display: block; }
    .flow-svg text { user-select: none; }
    .node-card { transition: filter 0.25s ease; cursor: pointer; }
    .node-card:hover { filter: brightness(1.12); }
    .node-active { filter: drop-shadow(0 0 14px rgba(56, 189, 248, 0.65)); }
    .edge-base { fill: none; stroke-linecap: round; stroke-linejoin: round; opacity: 0.28; transition: opacity 0.25s ease; }
    .edge-active { opacity: 0.95; stroke-dasharray: 6 6; animation: dashFlow 0.8s linear infinite; }
    @keyframes dashFlow { to { stroke-dashoffset: -24; } }
    .pulse-ring { transform-box: fill-box; transform-origin: center; animation: pulseRing 1.3s ease-out infinite; }
    @keyframes pulseRing { 0% { transform: scale(0.8); opacity: 0.9; } 100% { transform: scale(2.4); opacity: 0; } }
    .sidebar { display: flex; flex-direction: column; gap: 16px; }
    .badge-row { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; }
    .eyebrow { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: var(--primary); }
    .step-counter { font-size: 12px; font-family: var(--mono); padding: 2px 8px; border-radius: 6px; background: var(--content); border: 1px solid var(--border); }
    .step-title { font-size: 16px; font-weight: 700; }
    .step-sub { font-size: 12px; font-family: var(--mono); color: var(--muted); margin-top: 2px; }
    .step-desc { font-size: 13px; margin-top: 10px; color: var(--text); }
    .interview-box { margin-top: 12px; background: var(--content); border: 1px solid var(--border); border-radius: 10px; padding: 12px; }
    .interview-box h4 { font-size: 12px; color: var(--primary); margin-bottom: 4px; }
    .interview-box p { font-size: 12px; color: var(--muted); }
    .step-list { display: flex; flex-direction: column; gap: 6px; margin-top: 12px; }
    .step-item {
      width: 100%;
      text-align: left;
      padding: 7px 10px;
      border-radius: 8px;
      border: none;
      font-size: 12px;
      background: var(--content);
      color: var(--muted);
      cursor: pointer;
    }
    .step-item:hover { color: var(--text); }
    .step-item.active { background: var(--primary); color: var(--primary-fg); font-weight: 600; }
    a { color: var(--primary); text-decoration: none; }
    a:hover { text-decoration: underline; }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="panel">
      <header>
        <div class="title">
          <h1>Enterprise Telecom CVM Retention &amp; Next-Best-Action Cockpit</h1>
          <p>Polars Streaming (22.98M tx) &middot; LightGBM GOSS + Isotonic Calibration &middot; TreeSHAP &middot; Async FastAPI (&lt;10ms P95)</p>
        </div>
        <div class="pill-row">
          <div class="kpi-pill">Scale: <strong>22.98M tx / 971K users</strong></div>
          <div class="kpi-pill">PR-AUC: <strong>0.9331</strong> (Feb Ablation: <strong>0.7434</strong>)</div>
          <div class="kpi-pill">Cost-Utility T*: <strong>0.18 (+$31.3K)</strong></div>
          <div class="kpi-pill">Polars 50K: <strong>0.413s (5.65x)</strong></div>
        </div>
      </header>
      <nav class="tabs" role="tablist">
        <button class="tab-btn active" onclick="switchTab('tab-live', this)">1. Live Scoring &amp; NBA Test</button>
        <button class="tab-btn" onclick="switchTab('tab-eval', this)">2. Evaluation &amp; Project Summary</button>
        <button class="tab-btn" onclick="switchTab('tab-arch', this)">3. Live Architecture Flow Visualizer</button>
      </nav>
    </div>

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

          <div class="controls-grid">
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
              <div style="font-size:12px;color:var(--muted);">Calibrated 30d Churn Probability</div>
              <div id="probVal" class="score-val">--%</div>
              <span id="flagBadge" class="badge badge-warn">THRESHOLD T* = 0.18</span>
              <div class="meter-track">
                <div id="probBar" class="meter-fill" style="width:0%;background:var(--primary);"></div>
                <div id="tPin" class="threshold-pin" style="left:18%;" title="Optimal Threshold T*"></div>
              </div>
            </div>
            <div class="score-box">
              <div style="font-size:12px;color:var(--muted);">Commercial Segmentation &amp; Guardrail</div>
              <div id="tierSummary" style="font-size:15px;font-weight:700;margin:6px 0;">--</div>
              <div id="guardrailBadge" class="badge badge-ok">Checking guardrails...</div>
            </div>
          </div>

          <div class="nba-box">
            <div style="font-size:11px;text-transform:uppercase;letter-spacing:0.06em;color:var(--muted);">Prescribed Next-Best-Action</div>
            <div id="nbaAction" class="nba-title">--</div>
            <p id="nbaRationale" class="nba-rationale">Waiting for prediction...</p>
          </div>

          <h2 style="margin-top:8px;">
            <span>Exact TreeSHAP Feature Attributions (&phi;&#7522;)</span>
            <span style="font-size:11px;text-transform:none;">Red = Increases Churn &middot; Green = Retains</span>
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

    <!-- ================= TAB 3: SAMPLE.HTML-STYLE ANIMATED ARCHITECTURE FLOW ================= -->
    <div id="tab-arch" class="tab-panel">
      <div class="panel">
        <div class="arch-header-bar">
          <div>
            <h2 style="font-size:16px;font-weight:700;margin:0;color:var(--text);">Telecom CVM Churn &amp; NBA — Live Architecture Flow</h2>
            <p style="font-size:12px;color:var(--muted);margin-top:2px;">
              5-Stage Real-Time Scoring Pipeline &middot; Polars Streaming (5.65x) &middot; LightGBM GOSS + Isotonic &middot; TreeSHAP (1.20ms) &middot; T* = 0.18
            </p>
          </div>
          <div class="arch-controls">
            <button id="btnPlay" class="btn btn-primary">Pause</button>
            <button id="btnStep" class="btn">Next Step</button>
            <button id="btnReplay" class="btn">Replay</button>
            <label style="font-size:12px;color:var(--muted);display:flex;align-items:center;gap:6px;margin-left:6px;">
              Speed
              <select id="speedSelect">
                <option value="0.6">0.6x</option>
                <option value="1" selected>1.0x</option>
                <option value="1.6">1.6x</option>
                <option value="2.4">2.4x</option>
              </select>
            </label>
          </div>
        </div>
        <div class="scenarios">
          <span style="font-size:12px;color:var(--muted);font-weight:600;">Flow Scenario:</span>
          <button data-scenario="billing" class="scenario-btn"></button>
          <button data-scenario="velocity" class="scenario-btn"></button>
          <button data-scenario="promoter" class="scenario-btn"></button>
          <button data-scenario="suppressed" class="scenario-btn"></button>
          <button data-scenario="offline" class="scenario-btn"></button>
        </div>
      </div>

      <div class="main-grid">
        <div class="panel svg-wrap">
          <svg id="archSvg" viewBox="0 0 1120 790" class="flow-svg">
            <defs>
              <filter id="glowCyan" x="-80%" y="-80%" width="260%" height="260%">
                <feGaussianBlur stdDeviation="5" result="blur" />
                <feMerge>
                  <feMergeNode in="blur" />
                  <feMergeNode in="blur" />
                  <feMergeNode in="SourceGraphic" />
                </feMerge>
              </filter>
              <marker id="arrowMuted" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                <path d="M 0 1 L 10 5 L 0 9 z" fill="#64748b" />
              </marker>
              <marker id="arrowActive" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
                <path d="M 0 1 L 10 5 L 0 9 z" fill="#38bdf8" />
              </marker>
            </defs>

            <!-- Center & Right Containers matching sample.html geometry -->
            <rect x="330" y="200" width="460" height="565" rx="14" fill="#0f172a" fill-opacity="0.55" stroke="#a855f7" stroke-opacity="0.45" stroke-width="1.5" stroke-dasharray="6 4" />
            <text x="560" y="222" text-anchor="middle" fill="#c084fc" font-size="12" font-weight="700" letter-spacing="0.06em">5-STAGE REAL-TIME SCORING &amp; NBA ENGINE (app/main.py)</text>

            <rect x="830" y="20" width="270" height="395" rx="14" fill="#0f172a" fill-opacity="0.55" stroke="#f97316" stroke-opacity="0.45" stroke-width="1.5" stroke-dasharray="6 4" />
            <text x="965" y="42" text-anchor="middle" fill="#fb923c" font-size="12" font-weight="700" letter-spacing="0.06em">DATA, CACHE &amp; MODEL TIER</text>

            <!-- Edges -->
            <path id="edge-client-api" class="edge-base" d="M 280 85 L 350 85" stroke="#818cf8" stroke-width="3" marker-end="url(#arrowMuted)" />
            <text x="315" y="74" text-anchor="middle" fill="#94a3b8" font-size="11">POST /v1/predict</text>

            <path id="edge-api-client" class="edge-base" d="M 350 132 L 280 132" stroke="#34d399" stroke-width="3" marker-end="url(#arrowMuted)" />
            <text x="315" y="152" text-anchor="middle" fill="#94a3b8" font-size="11">NBA + SHAP JSON</text>

            <path id="edge-api-s0" class="edge-base" d="M 560 165 L 560 238" stroke="#c084fc" stroke-width="3" marker-end="url(#arrowMuted)" />
            <text x="620" y="192" text-anchor="middle" fill="#94a3b8" font-size="11">predict_churn()</text>

            <path id="edge-s0-s1" class="edge-base" d="M 560 322 L 560 348" stroke="#94a3b8" stroke-width="3" marker-end="url(#arrowMuted)" />
            <path id="edge-s1-s2" class="edge-base" d="M 560 432 L 560 458" stroke="#94a3b8" stroke-width="3" marker-end="url(#arrowMuted)" />
            <path id="edge-s2-s3" class="edge-base" d="M 560 546 L 560 572" stroke="#94a3b8" stroke-width="3" marker-end="url(#arrowMuted)" />
            <path id="edge-s3-s4" class="edge-base" d="M 560 656 L 560 682" stroke="#94a3b8" stroke-width="3" marker-end="url(#arrowMuted)" />

            <path id="edge-api-cache" class="edge-base" d="M 770 100 L 850 100" stroke="#22d3ee" stroke-width="2.5" marker-end="url(#arrowMuted)" />
            <path id="edge-s1-models" class="edge-base" d="M 765 390 L 812 390 L 812 200 L 850 200" stroke="#fb923c" stroke-width="2.5" marker-end="url(#arrowMuted)" />
            <path id="edge-s2-models" class="edge-base" d="M 765 502 L 822 502 L 822 214 L 850 214" stroke="#22d3ee" stroke-width="2.5" marker-end="url(#arrowMuted)" />
            <path id="edge-s3-api" class="edge-base" d="M 355 614 L 315 614 L 315 110 L 350 110" stroke="#60a5fa" stroke-width="2.5" marker-end="url(#arrowMuted)" />
            <path id="edge-s4-api" class="edge-base" d="M 355 724 L 298 724 L 298 118 L 350 118" stroke="#f472b6" stroke-width="2.5" marker-end="url(#arrowMuted)" />

            <path id="edge-s4-exits" class="edge-base" d="M 765 724 L 806 724 L 806 670 L 850 670" stroke="#ec4899" stroke-width="2.5" marker-end="url(#arrowMuted)" />
            <path id="edge-ingest-cache" class="edge-base" d="M 150 480 L 150 775 L 1105 775 L 1105 100 L 1080 100" stroke="#2dd4bf" stroke-width="2.5" marker-end="url(#arrowMuted)" />
            <text x="610" y="766" text-anchor="middle" fill="#2dd4bf" font-size="12">Offline Polars Stream Sink -> Parquet Feature Store &amp; Models</text>

            <!-- LEFT TIER CARDS -->
            <g id="node-client" class="node-card" data-node="client">
              <rect x="20" y="25" width="260" height="150" rx="12" fill="#111827" stroke="#6366f1" stroke-width="2" />
              <text x="150" y="50" text-anchor="middle" fill="#818cf8" font-size="13" font-weight="700">CLIENT / CRM &amp; COCKPIT</text>
              <text x="36" y="74" fill="#e2e8f0" font-size="12">&bull; Interactive UI (/ &amp; /demo)</text>
              <text x="36" y="96" fill="#e2e8f0" font-size="12">&bull; POST /v1/predict &amp; /v1/explain</text>
              <text x="36" y="118" fill="#e2e8f0" font-size="12">&bull; GET /v1/predict/{id} O(1)</text>
              <text x="36" y="140" fill="#e2e8f0" font-size="12">&bull; Live SHAP Bars &amp; NBA Cards</text>
              <text x="36" y="160" fill="#94a3b8" font-size="12">app/demo_ui.py &middot; Swagger /docs</text>
            </g>

            <g id="node-ingestion" class="node-card" data-node="ingestion">
              <rect x="20" y="240" width="260" height="240" rx="12" fill="#0d1b1e" stroke="#14b8a6" stroke-width="2" />
              <text x="150" y="266" text-anchor="middle" fill="#2dd4bf" font-size="13" font-weight="700">OFFLINE POLARS PIPELINE</text>
              <text x="36" y="292" fill="#cbd5e1" font-size="12">22.98M tx &middot; 18.40M logs</text>
              <text x="36" y="316" fill="#cbd5e1" font-size="12">1. Cutoff Mask (&lt;= 20170331)</text>
              <text x="36" y="340" fill="#cbd5e1" font-size="12">2. Train-Only Age/City Fit</text>
              <text x="36" y="364" fill="#cbd5e1" font-size="12">3. 7d/30d Velocity + RFM + tNPS</text>
              <text x="36" y="388" fill="#cbd5e1" font-size="12">4. 50K: 0.413s (5.65x vs Pandas)</text>
              <text x="36" y="412" fill="#cbd5e1" font-size="12">5. Snappy Parquet Sinks (19.75s)</text>
              <text x="36" y="446" fill="#5eead4" font-size="12" font-weight="600">970,960 Subscribers</text>
              <text x="36" y="466" fill="#94a3b8" font-size="12">src/data_pipeline.py &middot; feature_eng</text>
            </g>

            <g id="node-docker" class="node-card" data-node="docker">
              <rect x="20" y="510" width="260" height="190" rx="12" fill="#09182a" stroke="#0284c7" stroke-width="2" />
              <text x="150" y="536" text-anchor="middle" fill="#38bdf8" font-size="13" font-weight="700">DOCKER CONTAINER</text>
              <text x="36" y="562" fill="#cbd5e1" font-size="12">python:3.11-slim (cvmuser)</text>
              <text x="36" y="586" fill="#cbd5e1" font-size="12">Multi-stage /opt/venv &middot; Port 8000</text>
              <text x="36" y="612" fill="#7dd3fc" font-size="12">&bull; 377MB Compressed Image</text>
              <text x="36" y="636" fill="#7dd3fc" font-size="12">&bull; 50K RAM Parquet Cache Loaded</text>
              <text x="36" y="660" fill="#34d399" font-size="12" font-weight="600">&bull; 9.38ms P95 (SLA &lt;45ms)</text>
              <text x="36" y="684" fill="#94a3b8" font-size="12">Dockerfile &middot; 14 pytest passing</text>
            </g>

            <!-- CENTER GATEWAY + 5 STAGES -->
            <g id="node-api" class="node-card" data-node="api">
              <rect x="350" y="25" width="420" height="140" rx="12" fill="#0f1f1c" stroke="#10b981" stroke-width="2" />
              <text x="560" y="50" text-anchor="middle" fill="#34d399" font-size="13" font-weight="700">FASTAPI ASGI GATEWAY (app/main.py)</text>
              <text x="368" y="74" fill="#d1fae5" font-size="12">&bull; Lifespan Warmup: Models + TreeExplainer + 50K Cache</text>
              <text x="368" y="96" fill="#d1fae5" font-size="12">&bull; POST /v1/predict | GET /v1/predict/{id} | POST /v1/explain</text>
              <text x="368" y="118" fill="#d1fae5" font-size="12">&bull; AnyIO run_in_threadpool (Unblocked Async Loop)</text>
              <text x="368" y="140" fill="#a7f3d0" font-size="12">&bull; 9.38ms P95 POST / 9.72ms P95 Cached GET</text>
            </g>

            <g id="node-s0" class="node-card" data-node="s0">
              <rect x="355" y="238" width="410" height="84" rx="10" fill="#1f1215" stroke="#ef4444" stroke-width="2" />
              <text x="372" y="260" fill="#f87171" font-size="13" font-weight="700">Stage 0: Schema Validation &amp; Proxy tNPS Guard</text>
              <text x="372" y="282" fill="#e5e7eb" font-size="12">Pydantic v2 KKBox bounds (city &gt;= -1, registered_via &gt;= -1)</text>
              <text x="372" y="304" fill="#fca5a5" font-size="12">Derives 0-10 behavioral tNPS &amp; maps 26-col numpy vector</text>
            </g>

            <g id="node-s1" class="node-card" data-node="s1">
              <rect x="355" y="348" width="410" height="84" rx="10" fill="#1c1912" stroke="#f59e0b" stroke-width="2" />
              <text x="372" y="370" fill="#fbbf24" font-size="13" font-weight="700">Stage 1: Threadpool LightGBM GOSS Inference</text>
              <text x="372" y="392" fill="#e5e7eb" font-size="12">220 GOSS trees (top_rate=0.25, scale_pos_weight=10.15)</text>
              <text x="372" y="414" fill="#fcd34d" font-size="12">0.9331 PR-AUC (Official) | 0.7434 PR-AUC (Feb Pre-Renewal)</text>
            </g>

            <g id="node-s2" class="node-card" data-node="s2">
              <rect x="355" y="458" width="410" height="88" rx="10" fill="#0f1c24" stroke="#06b6d4" stroke-width="2" />
              <text x="372" y="480" fill="#22d3ee" font-size="13" font-weight="700">Stage 2: Validation Isotonic Calibration</text>
              <text x="372" y="502" fill="#e5e7eb" font-size="12">IsotonicRegression fitted strictly on Val (n=145,644)</text>
              <text x="372" y="524" fill="#67e8f9" font-size="12">Cuts Brier error -44.87% (0.0320 -&gt; 0.0176) for true ROI</text>
            </g>

            <g id="node-s3" class="node-card" data-node="s3">
              <rect x="355" y="572" width="410" height="84" rx="10" fill="#11192b" stroke="#3b82f6" stroke-width="2" />
              <text x="372" y="594" fill="#60a5fa" font-size="13" font-weight="700">Stage 3: Exact TreeSHAP Attribution Engine</text>
              <text x="372" y="616" fill="#e5e7eb" font-size="12">TreeExplainer (tree_path_dependent) &middot; 1.20ms P50 / 1.72ms P95</text>
              <text x="372" y="638" fill="#93c5fd" font-size="12">Top drivers: expiration, recency, cancellation, ARPU, velocity</text>
            </g>

            <g id="node-s4" class="node-card" data-node="s4">
              <rect x="355" y="682" width="410" height="84" rx="10" fill="#22111d" stroke="#ec4899" stroke-width="2" />
              <text x="372" y="704" fill="#f472b6" font-size="13" font-weight="700">Stage 4: Cost-Utility NBA Policy &amp; Guardrail</text>
              <text x="372" y="726" fill="#e5e7eb" font-size="12">Threshold T* = 0.18 (+$31,284.00 net retained profit lift)</text>
              <text x="372" y="748" fill="#f9a8d4" font-size="12">7 actions routed by CLV + SHAP + tNPS (0 Detractor upsells)</text>
            </g>

            <!-- RIGHT DATA / ARTIFACT / BENCHMARK TIER -->
            <g id="node-cache" class="node-card" data-node="cache">
              <rect x="850" y="62" width="230" height="82" rx="10" fill="#1e293b" stroke="#f97316" stroke-width="1.5" />
              <text x="965" y="84" text-anchor="middle" fill="#fed7aa" font-size="12" font-weight="700">50K Parquet RAM Cache</text>
              <text x="965" y="106" text-anchor="middle" fill="#cbd5e1" font-size="12">test_features.parquet (50,000)</text>
              <text x="965" y="128" text-anchor="middle" fill="#94a3b8" font-size="12">O(1) dict lookup &middot; Zero disk I/O</text>
            </g>

            <g id="node-models" class="node-card" data-node="models">
              <rect x="850" y="160" width="230" height="82" rx="10" fill="#1e293b" stroke="#f97316" stroke-width="1.5" />
              <text x="965" y="182" text-anchor="middle" fill="#fed7aa" font-size="12" font-weight="700">Pre-Warmed Artifacts</text>
              <text x="965" y="204" text-anchor="middle" fill="#cbd5e1" font-size="12">champion_lgbm.joblib (785KB)</text>
              <text x="965" y="226" text-anchor="middle" fill="#94a3b8" font-size="12">isotonic_calibrator + metadata</text>
            </g>

            <g id="node-hf" class="node-card" data-node="hf">
              <rect x="850" y="258" width="230" height="68" rx="10" fill="#1e293b" stroke="#f97316" stroke-width="1.5" />
              <text x="965" y="282" text-anchor="middle" fill="#fed7aa" font-size="12" font-weight="700">Hugging Face Hub Lake</text>
              <text x="965" y="304" text-anchor="middle" fill="#cbd5e1" font-size="12">athrvmrjkr/telecom-cvm-kkbox</text>
            </g>

            <g id="node-psi" class="node-card" data-node="psi">
              <rect x="850" y="340" width="230" height="62" rx="10" fill="#1e293b" stroke="#f97316" stroke-width="1.5" />
              <text x="965" y="364" text-anchor="middle" fill="#fed7aa" font-size="12" font-weight="700">PSI Drift Audit (25 Feats)</text>
              <text x="965" y="386" text-anchor="middle" fill="#cbd5e1" font-size="12">24/25 OK &middot; tenure_days=0.2926</text>
            </g>

            <g id="node-bench" class="node-card" data-node="bench">
              <rect x="850" y="430" width="230" height="150" rx="10" fill="#0f1d15" stroke="#22c55e" stroke-width="1.5" />
              <text x="965" y="454" text-anchor="middle" fill="#4ade80" font-size="12" font-weight="700">VERIFIED BENCHMARKS</text>
              <text x="866" y="480" fill="#dcfce7" font-size="12">&bull; PR-AUC: 0.9331 (0.7434 Feb)</text>
              <text x="866" y="502" fill="#dcfce7" font-size="12">&bull; Brier: 0.0176 (-44.87%)</text>
              <text x="866" y="524" fill="#dcfce7" font-size="12">&bull; Profit Lift: +$31,284 (T*=0.18)</text>
              <text x="866" y="546" fill="#dcfce7" font-size="12">&bull; FastAPI P95: 9.38ms (&lt;45ms)</text>
              <text x="866" y="566" fill="#86efac" font-size="12">benchmarks/*.json</text>
            </g>

            <g id="node-exits" class="node-card" data-node="exits">
              <rect x="850" y="596" width="230" height="150" rx="10" fill="#1f1218" stroke="#e11d48" stroke-width="1.5" />
              <text x="965" y="620" text-anchor="middle" fill="#fb7185" font-size="12" font-weight="700">NBA &amp; GUARDRAIL EXITS</text>
              <text x="866" y="644" fill="#ffe4e6" font-size="12">&bull; Detractor -&gt; Never Upsell</text>
              <text x="866" y="668" fill="#ffe4e6" font-size="12">&bull; P &gt;= 0.18 -&gt; Targeted Retention</text>
              <text x="866" y="692" fill="#ffe4e6" font-size="12">&bull; P &lt; 0.18 Passive -&gt; ACTION_NONE</text>
              <text x="866" y="716" fill="#fda4af" font-size="12">Promoter Only -&gt; Family Upsell</text>
            </g>

            <!-- GLOWING COMET TRACER LAYER (exact sample.html technique) -->
            <g id="dotLayer" style="pointer-events: none;">
              <circle id="dotTrail3" r="4" fill="#38bdf8" opacity="0" />
              <circle id="dotTrail2" r="5.5" fill="#38bdf8" opacity="0" />
              <circle id="dotTrail1" r="7" fill="#38bdf8" opacity="0" />
              <circle id="dotHalo" r="14" fill="#38bdf8" opacity="0" class="pulse-ring" />
              <circle id="dotCore" r="7.5" fill="#ffffff" stroke="#38bdf8" stroke-width="3" filter="url(#glowCyan)" opacity="0" />
            </g>
          </svg>
        </div>

        <div class="sidebar">
          <div class="panel">
            <div class="badge-row">
              <span class="eyebrow">Live Packet Telemetry</span>
              <span id="stepCounter" class="step-counter">Step 1 / 1</span>
            </div>
            <h2 id="stepTitle" class="step-title"></h2>
            <p id="stepSubtitle" class="step-sub"></p>
            <p id="stepDescription" class="step-desc"></p>
            <div class="interview-box">
              <h4>Interview Talking Point</h4>
              <p id="stepInterview"></p>
            </div>
            <div id="stepList" class="step-list"></div>
          </div>

          <div class="panel">
            <div class="badge-row">
              <span class="eyebrow" style="color:var(--muted);">Component Inspector</span>
              <span style="font-size:12px;color:var(--muted);">Click any box</span>
            </div>
            <h3 id="inspTitle" style="font-size:14px;font-weight:700;margin-bottom:6px;">Select a component on the diagram</h3>
            <p id="inspBody" style="font-size:12px;color:var(--muted);">
              Click any architectural block to inspect exact files, models, memory budgets, and design trade-offs to mention in interviews.
            </p>
          </div>
        </div>
      </div>
    </div>
  </div>

  <script>
    // =========================================================================
    // TAB 1 & TAB 2: LIVE CVM SCORING + EVALUATION SUMMARY
    // =========================================================================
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
      if (tabId === "tab-arch") {
        renderStepUI();
        positionDot();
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
        fetch("/v1/predict", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(currentState) }),
        fetch("/v1/explain", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(currentState) })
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
      document.getElementById("latencyBadge").textContent = "Server " + pred.inference_latency_ms.toFixed(2) + " ms (SLA <45 ms)";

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

    // =========================================================================
    // TAB 3: SAMPLE.HTML-STYLE ANIMATED ARCHITECTURE VISUALIZER ENGINE
    // =========================================================================
    const SCENARIOS = {
      billing: {
        label: "1. Billing Friction Recovery (Detractor)",
        color: "#38bdf8",
        steps: [
          {
            edge: "edge-client-api",
            node: "client",
            title: "Subscriber Scoring Request Arrives",
            subtitle: "POST /v1/predict -> app/main.py",
            desc: "CRM or Demo UI sends subscriber telemetry (auto_renew dropped 1->0, ARPU=$220, 4 days until expiration) to the async FastAPI gateway.",
            interview: "Explain why FastAPI uses lifespan pre-warming + Pydantic v2 schemas: zero cold model loads on request path and strict boundary checks matching real KKBox values (city >= -1)."
          },
          {
            edge: "edge-api-s0",
            node: "s0",
            title: "Stage 0: Schema Check & Proxy tNPS Derivation",
            subtitle: "Pydantic v2 + _compute_proxy_tnps()",
            desc: "Validates 26 input features and infers behavioral Proxy tNPS = 2.0 (DETRACTOR) from auto-renew cancellation and billing friction.",
            interview: "Because telco operators track NPS to prevent irritating unhappy callers, we infer Proxy tNPS from behavioral friction even when live survey scores are absent."
          },
          {
            edge: "edge-s1-models",
            node: "s1",
            title: "Stage 1: Threadpool LightGBM GOSS Inference",
            subtitle: "run_in_threadpool -> champion_lgbm.joblib (220 trees)",
            desc: "CPU scoring is offloaded via AnyIO threadpool so the asyncio loop never blocks. LightGBM GOSS (trained with scale_pos_weight=10.15) outputs raw propensity.",
            interview: "Highlight why we chose algorithmic scale_pos_weight over SMOTE: SMOTE creates synthetic minority neighbors that distort true calibrated probabilities and fail to scale across 970K rows."
          },
          {
            edge: "edge-s2-models",
            node: "s2",
            title: "Stage 2: Validation Isotonic Calibration",
            subtitle: "isotonic_calibrator.joblib (-44.87% Brier error)",
            desc: "Maps raw boosted log-odds onto true empirical 30-day churn probability (0.3447 -> 34.47%), fixing scale_pos_weight upward probability distortion.",
            interview: "Cost-Utility math E[Profit] = TP*(CLV*r - C) - FP*C is meaningless without calibrated probabilities—Isotonic Regression cuts Brier error from 0.0320 to 0.0176 strictly on Val."
          },
          {
            edge: "edge-s3-api",
            node: "s3",
            title: "Stage 3: Exact Local TreeSHAP Explanation",
            subtitle: "TreeExplainer(tree_path_dependent) · 1.20ms P50",
            desc: "Computes exact polynomial-time Shapley attributions identifying auto_renew_ratio (+1.087) and days_since_last_tx (+0.791) as top root-cause churn pushers.",
            interview: "Unlike KernelSHAP (which perturbs thousands of background samples slowly), TreeSHAP exploits tree path structure in <1.72ms P95 to stay inside our 45ms SLA."
          },
          {
            edge: "edge-s4-exits",
            node: "exits",
            title: "Stage 4: NBA Prescribes Recovery & Blocks Up-Sell",
            subtitle: "P >= T* (0.18) · ACTION_REVERT_AUTOPAY_CASHBACK",
            desc: "Routes subscriber to UPI auto-pay cashback retry while Detractor guardrail enforces 0 up-sells, returning JSON + cockpit view in ~6.6ms.",
            interview: "T* = 0.18 delivers +$31,284 net retained profit lift on 145K holdout rows vs 0.50, and our Golden CVM Rule guarantees 0 Detractors ever receive an irritating up-sell."
          }
        ]
      },
      velocity: {
        label: "2. Silent Usage Collapse (5GB Booster)",
        color: "#f59e0b",
        steps: [
          {
            edge: "edge-api-cache",
            node: "cache",
            title: "O(1) Cache Lookup from 50K Parquet Store",
            subtitle: "GET /v1/predict/{customer_id} -> RAM ModelRegistry",
            desc: "For batch-scored holdout subscribers, FastAPI pulls the 26-feature vector directly from pre-warmed 50K RAM dictionary with zero disk I/O.",
            interview: "Caching 50,000 float64 feature vectors in RAM takes minimal memory (~10MB) and cuts P95 lookup + scoring + TreeSHAP latency to 9.72ms."
          },
          {
            edge: "edge-s0-s1",
            node: "s1",
            title: "Early-Warning Usage Decay Detected",
            subtitle: "usage_velocity_7_30 = 0.10 (Feb Pre-Renewal Signal)",
            desc: "Billing is still active (days_until_expiration=18), yet 7-day listening collapsed 90% below the 30-day average.",
            interview: "Cite your 3-Regime Temporal Ablation: adding March 7d-vs-30d usage velocity on top of Feb-only billing raised PR-AUC by +0.0702 (0.6732 -> 0.7434) before billing ever failed."
          },
          {
            edge: "edge-s2-s3",
            node: "s3",
            title: "TreeSHAP Pinpoints Behavioral Velocity",
            subtitle: "primary_driver = usage_velocity_7_30 / mean_daily_secs_7d",
            desc: "SHAP confirms usage velocity is the #1 churn driver rather than price or payment failure.",
            interview: "Two subscribers with identical churn score 0.45 need totally different treatments—TreeSHAP lets CVM separate billing retry from service-quality recovery."
          },
          {
            edge: "edge-s4-api",
            node: "api",
            title: "ACTION_SERVICE_RECOVERY_DATA_BOOSTER Dispatched",
            subtitle: "5GB High-Speed Recovery Booster + Network Check",
            desc: "NBA triggers a complimentary 5GB booster instead of wasting discount margin, streaming back in 9.38ms P95.",
            interview: "Prescriptive intervention matches cause to cure—fixing engagement decay without unnecessarily eroding ARPU via perpetual tariff discounts."
          }
        ]
      },
      promoter: {
        label: "3. Loyal Promoter Up-Sell (Safe Guardrail)",
        color: "#10b981",
        steps: [
          {
            edge: "edge-client-api",
            node: "client",
            title: "Loyal Long-Tenure Subscriber Scored",
            subtitle: "tenure=920d · velocity=1.24 · auto_renew=1",
            desc: "High-engagement advocate on long-term plan enters scoring pipeline.",
            interview: "Retention models shouldn't just stop churn—CVM engines also safely qualify high-margin cross-sell candidates."
          },
          {
            edge: "edge-s1-s2",
            node: "s2",
            title: "Low Risk Verified Below Optimal T* = 0.18",
            subtitle: "Calibrated P(Churn) = 4.2% < 0.18",
            desc: "Isotonic calibration places subscriber safely in LOW risk tier.",
            interview: "Setting classify_risk_tier directly on T*=0.18 eliminates any gap between statistical flagging and commercial NBA routing."
          },
          {
            edge: "edge-s3-s4",
            node: "s4",
            title: "Stage 4: Promoter + Engagement Eligibility Gate",
            subtitle: "tNPS >= 9.0 (PROMOTER) & velocity >= 0.85 & HIGH/MED CLV",
            desc: "Every commercial safety condition passes; cleared for convergence cross-sell.",
            interview: "Out of 5,000 real KKBox holdout tests, 1,433 Promoters qualified cleanly while 0 Detractors leaked into up-sells."
          },
          {
            edge: "edge-s4-exits",
            node: "exits",
            title: "ACTION_UPSELL_FAMILY_BUNDLE Approved",
            subtitle: "Safe Fiber / Family Convergence Offer",
            desc: "Returns prescriptive up-sell recommendation lifting household CLV and retention stickiness.",
            interview: "Connects ML calibration directly to ARPU expansion—the exact commercial KPI _VOIS CVM teams own."
          }
        ]
      },
      suppressed: {
        label: "4. Cost-Utility Margin Protection (ACTION_NONE)",
        color: "#ec4899",
        steps: [
          {
            edge: "edge-api-s0",
            node: "api",
            title: "Low-Propensity Passive Subscriber",
            subtitle: "Calibrated P(Churn) = 0.09 < T* (0.18)",
            desc: "Subscriber has mild passive sentiment but stays below the economic intervention threshold.",
            interview: "Naive blanket campaigns treating everyone lose -$1,153,968 on this 145K holdout cohort because $15 incentives are wasted on non-churners."
          },
          {
            edge: "edge-s2-s3",
            node: "s4",
            title: "Cost-Utility Breakeven Guard Suppresses Offer",
            subtitle: "Expected Save ($120 * 0.65 * 0.09 = $7.02) < Offer Cost ($15)",
            desc: "Net expected value of calling or discounting this user is negative, so NBA routes to ACTION_NONE.",
            interview: "Walk through the exact profit math on the whiteboard: Net Profit(T) = TP*(CLV*0.65 - 15) - FP*15 peaks at T*=0.18 (+$31,284 over 0.50)."
          },
          {
            edge: "edge-s4-exits",
            node: "exits",
            title: "ACTION_NONE Preserves Commercial EBITDA",
            subtitle: "Zero Discount Leakage",
            desc: "Zero promotional budget spent; telemetry logged for future cohort drift audits.",
            interview: "On 5,000 holdout users, 3,012 margin-safe accounts cleanly returned ACTION_NONE."
          }
        ]
      },
      offline: {
        label: "5. Offline 22.98M Polars Streaming & PSI",
        color: "#2dd4bf",
        steps: [
          {
            edge: "edge-ingest-cache",
            node: "ingestion",
            title: "Polars Lazy Scan Across 22.98M Transactions",
            subtitle: "scan_parquet + mask <= 20170331 + sink_parquet (22.98s)",
            desc: "Streams 22.98M KKBox transactions and 18.40M logs inside 16GB RAM via projection/predicate pushdown, fitting medians strictly on Train.",
            interview: "Benchmarked head-to-head on 50K real KKBox users (840K tx): Polars cut latency 82.31% (2.334s Pandas -> 0.413s Polars, 5.65x faster) and Python heap from 229MB to 0.04MB."
          },
          {
            edge: "edge-ingest-cache",
            node: "psi",
            title: "PSI Covariate Drift Audit & Docker Packaging",
            subtitle: "24/25 features stable (<0.0001) | tenure_days=0.2926 alert",
            desc: "Generates Snappy Parquet stores, serialized joblib models, diagnostic PNGs, and PSI drift reports, packaged into a 377MB non-root Docker image.",
            interview: "Demonstrate production MLOps discipline: monitoring catches covariate shift (tenure_days PSI=0.29) automatically before silent accuracy degradation."
          }
        ]
      }
    };

    const NODE_INFO = {
      client: {
        title: "Client / CRM & Interactive Cockpit (app/demo_ui.py)",
        body: "Zero-build Vanilla HTML5/CSS3/ES6 UI served at / and /demo alongside Swagger /docs. Supports instant persona simulation, real 50K holdout lookups, live TreeSHAP waterfall bars, and this interactive architecture tracer."
      },
      api: {
        title: "FastAPI ASGI Gateway (app/main.py)",
        body: "Pre-warms champion LightGBM, Isotonic Calibrator, TreeSHAP TreeExplainer, and 50,000 test_features.parquet vectors into RAM at startup lifespan. Offloads CPU inference via run_in_threadpool for 9.38ms P95 (<45ms SLA)."
      },
      ingestion: {
        title: "Offline Polars Streaming Engine (src/data_pipeline.py & feature_engineering.py)",
        body: "Processes 22,978,755 transactions & 18,396,362 daily logs lazily within 16GB RAM. Enforces strict <= 20170331 cutoffs and train-only fitted statistics. Runs 5.65x faster than Pandas on 50K real KKBox (0.413s vs 2.334s)."
      },
      docker: {
        title: "Multi-Stage Production Docker Container (Dockerfile)",
        body: "Built on python:3.11-slim with isolated /opt/venv, libgomp1 OpenMP runtime, non-root cvmuser, and slim serving deps (requirements-serving.txt) -> 377MB compressed image passing live HTTP 200 smoke checks and 14 pytest unit tests."
      },
      s0: {
        title: "Stage 0: Pydantic v2 Guard & Behavioral Proxy tNPS (app/schemas.py)",
        body: "Validates 26 numerical inputs against verified real KKBox domain bounds (city >= -1, registered_via >= -1, promo negative elasticity) and derives 0-10 Proxy tNPS from billing friction, cancellation history, and usage decay."
      },
      s1: {
        title: "Stage 1: LightGBM GOSS Champion Model (src/train.py)",
        body: "Trained with Gradient-based One-Side Sampling (top_rate=0.25, other_rate=0.15) and algorithmic scale_pos_weight=10.15 (rejecting SMOTE). Achieves 0.9331 PR-AUC on Official Stage-2 and 0.7434 PR-AUC even without March billing."
      },
      s2: {
        title: "Stage 2: Non-Parametric Isotonic Calibration (src/train.py)",
        body: "Fitted strictly on held-out validation rows (n=145,644) to remove class-reweighting odds bias. Reduces Brier calibration error by 44.87% (0.0320 -> 0.0176) so Cost-Utility expected value math stays accurate."
      },
      s3: {
        title: "Stage 3: Exact Polynomial-Time TreeSHAP (src/explain.py)",
        body: "Uses shap.TreeExplainer with tree_path_dependent perturbation warmed at boot. Computes exact top positive & negative local feature attributions in 1.204ms P50 / 1.722ms P95."
      },
      s4: {
        title: "Stage 4: Cost-Utility T* & Prescriptive NBA Matrix (src/nba_engine.py)",
        body: "Anchors retention tiering directly on T*=0.18 (+$31,284 net retained profit lift over 0.50). Maps Risk Tier x CLV Tier x Top SHAP Driver x Proxy tNPS across 7 targeted retention/up-sell actions with hard Detractor protection."
      },
      cache: {
        title: "50K In-Memory Parquet Lookup Store",
        body: "Pre-loads 50,000 holdout subscriber feature vectors from data/processed/test_features.parquet into a Python dict during startup for O(1) instant customer_id scoring at 9.72ms P95."
      },
      models: {
        title: "Serialized Model Registry Artifacts (models/)",
        body: "Holds champion_lgbm.joblib (785KB), baseline_logreg.joblib, isotonic_calibrator.joblib, and model_metadata.json (recording T*=0.18 and exact feature ordering)."
      },
      hf: {
        title: "Hugging Face Cloud Data Lake (athrvmrjkr/telecom-cvm-kkbox)",
        body: "Zero-cost cloud Parquet store containing 22,978,755 transactions, 18,396,362 user logs, 6,769,473 members, and 970,960 churn targets uploaded straight from Kaggle via scripts/kaggle_to_hf.py."
      },
      psi: {
        title: "Population Stability Index Drift Monitor (src/monitoring.py)",
        body: "Audits 25 production features comparing Train vs OOT Holdout quantile bins. Verifies 24/25 features stable (<0.0001 PSI) while catching shift on tenure_days (PSI=0.29263 > 0.25 threshold)."
      },
      bench: {
        title: "Verified Benchmark & Ablation Telemetry (benchmarks/*.json)",
        body: "Stores reproducible empirical evidence: LogReg (0.7131) vs LightGBM (0.9331), 3-Regime Temporal Ablation (0.6732 -> 0.7434 -> 0.9331), Polars vs Pandas (5.65x), SHAP latency, and 250-req FastAPI SLA."
      },
      exits: {
        title: "Deterministic Commercial Guardrails & Exits",
        body: "Hard policy locks guarantee 0 Detractors ever get up-sell offers, suppress wasted discounts on low-risk Passives (ACTION_NONE), and route churners >= T* to billing vs usage vs VIP callback remedies."
      }
    };

    let currentScenarioKey = "billing";
    let stepIndex = 0;
    let progress = 0;
    let isPlaying = true;
    let speed = 1.0;
    let lastTs = null;
    const STEP_DURATION_MS = 2200;

    const dotCore = document.getElementById("dotCore");
    const dotHalo = document.getElementById("dotHalo");
    const dotTrail1 = document.getElementById("dotTrail1");
    const dotTrail2 = document.getElementById("dotTrail2");
    const dotTrail3 = document.getElementById("dotTrail3");

    const btnPlay = document.getElementById("btnPlay");
    const btnStep = document.getElementById("btnStep");
    const btnReplay = document.getElementById("btnReplay");
    const speedSelect = document.getElementById("speedSelect");

    function updateScenarioButtons() {
      document.querySelectorAll(".scenario-btn").forEach((btn) => {
        const key = btn.dataset.scenario;
        btn.textContent = SCENARIOS[key].label;
        btn.classList.toggle("active", key === currentScenarioKey);
      });
    }

    function renderStepUI() {
      const scenario = SCENARIOS[currentScenarioKey];
      const step = scenario.steps[stepIndex];

      document.getElementById("stepCounter").textContent = "Step " + (stepIndex + 1) + " / " + scenario.steps.length;
      document.getElementById("stepTitle").textContent = step.title;
      document.getElementById("stepSubtitle").textContent = step.subtitle;
      document.getElementById("stepDescription").textContent = step.desc;
      document.getElementById("stepInterview").textContent = step.interview;

      document.querySelectorAll(".edge-base").forEach((p) => {
        p.classList.remove("edge-active");
        p.setAttribute("marker-end", "url(#arrowMuted)");
      });
      document.querySelectorAll(".node-card").forEach((n) => n.classList.remove("node-active"));

      const activeEdge = document.getElementById(step.edge);
      if (activeEdge) {
        activeEdge.classList.add("edge-active");
        activeEdge.setAttribute("marker-end", "url(#arrowActive)");
      }
      const activeNode = document.getElementById("node-" + step.node);
      if (activeNode) activeNode.classList.add("node-active");

      const c = scenario.color;
      dotCore.setAttribute("stroke", c);
      dotHalo.setAttribute("fill", c);
      dotTrail1.setAttribute("fill", c);
      dotTrail2.setAttribute("fill", c);
      dotTrail3.setAttribute("fill", c);

      const listEl = document.getElementById("stepList");
      listEl.innerHTML = "";
      scenario.steps.forEach((s, i) => {
        const row = document.createElement("button");
        row.className = "step-item" + (i === stepIndex ? " active" : "");
        row.textContent = (i + 1) + ". " + s.title;
        row.onclick = () => {
          stepIndex = i;
          progress = 0;
          renderStepUI();
        };
        listEl.appendChild(row);
      });
    }

    function positionDot() {
      const scenario = SCENARIOS[currentScenarioKey];
      const step = scenario.steps[stepIndex];
      const path = document.getElementById(step.edge);
      if (!path || typeof path.getTotalLength !== "function") return;

      const totalLen = path.getTotalLength();
      if (!totalLen) return;
      const t = Math.max(0, Math.min(1, progress));
      const pt = path.getPointAtLength(t * totalLen);
      const t1 = path.getPointAtLength(Math.max(0, t - 0.045) * totalLen);
      const t2 = path.getPointAtLength(Math.max(0, t - 0.09) * totalLen);
      const t3 = path.getPointAtLength(Math.max(0, t - 0.135) * totalLen);

      dotCore.setAttribute("cx", pt.x);
      dotCore.setAttribute("cy", pt.y);
      dotCore.setAttribute("opacity", "1");

      dotHalo.setAttribute("cx", pt.x);
      dotHalo.setAttribute("cy", pt.y);
      dotHalo.setAttribute("opacity", "0.75");

      dotTrail1.setAttribute("cx", t1.x);
      dotTrail1.setAttribute("cy", t1.y);
      dotTrail1.setAttribute("opacity", t > 0.05 ? "0.6" : "0");

      dotTrail2.setAttribute("cx", t2.x);
      dotTrail2.setAttribute("cy", t2.y);
      dotTrail2.setAttribute("opacity", t > 0.1 ? "0.35" : "0");

      dotTrail3.setAttribute("cx", t3.x);
      dotTrail3.setAttribute("cy", t3.y);
      dotTrail3.setAttribute("opacity", t > 0.15 ? "0.18" : "0");
    }

    function tick(ts) {
      if (lastTs === null) lastTs = ts;
      const dt = ts - lastTs;
      lastTs = ts;

      if (isPlaying) {
        progress += (dt * speed) / STEP_DURATION_MS;
        if (progress >= 1) {
          progress = 0;
          const steps = SCENARIOS[currentScenarioKey].steps;
          stepIndex = (stepIndex + 1) % steps.length;
          renderStepUI();
        }
      }
      positionDot();
      requestAnimationFrame(tick);
    }

    document.querySelectorAll(".scenario-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        currentScenarioKey = btn.dataset.scenario;
        stepIndex = 0;
        progress = 0;
        isPlaying = true;
        btnPlay.textContent = "Pause";
        updateScenarioButtons();
        renderStepUI();
      });
    });

    btnPlay.addEventListener("click", () => {
      isPlaying = !isPlaying;
      btnPlay.textContent = isPlaying ? "Pause" : "Play";
    });

    btnStep.addEventListener("click", () => {
      const steps = SCENARIOS[currentScenarioKey].steps;
      stepIndex = (stepIndex + 1) % steps.length;
      progress = 0;
      renderStepUI();
      positionDot();
    });

    btnReplay.addEventListener("click", () => {
      stepIndex = 0;
      progress = 0;
      isPlaying = true;
      btnPlay.textContent = "Pause";
      renderStepUI();
    });

    speedSelect.addEventListener("change", (e) => {
      speed = parseFloat(e.target.value) || 1.0;
    });

    document.querySelectorAll(".node-card").forEach((nodeEl) => {
      nodeEl.addEventListener("click", () => {
        const key = nodeEl.dataset.node;
        const info = NODE_INFO[key];
        if (info) {
          document.getElementById("inspTitle").textContent = info.title;
          document.getElementById("inspBody").textContent = info.body;
        }
      });
    });

    async function init() {
      syncInputsFromState();
      updateScenarioButtons();
      renderStepUI();
      positionDot();
      requestAnimationFrame(tick);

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
