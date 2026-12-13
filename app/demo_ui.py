"""Self-contained interactive Enterprise Telecom CVM Demo Cockpit UI.

Served directly by FastAPI at `/` and `/demo` with zero external CDN dependencies
so live interview screen-shares work seamlessly offline or inside Docker.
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
      max-width: 1320px;
      margin: 0 auto;
      padding: 20px 24px 36px;
    }
    header {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 16px;
      padding-bottom: 16px;
      border-bottom: 1px solid var(--border);
      margin-bottom: 18px;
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
    .grid {
      display: grid;
      grid-template-columns: 1.02fr 1.18fr;
      gap: 18px;
      align-items: start;
    }
    @media (max-width: 980px) {
      .grid { grid-template-columns: 1fr; }
    }
    .card {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 18px;
    }
    .card h2 {
      margin: 0 0 12px;
      font-size: 0.95rem;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--muted);
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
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
    .meta-tags {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
    .shap-list {
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .shap-row {
      display: grid;
      grid-template-columns: 165px 1fr 70px;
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
    a { color: var(--accent); text-decoration: none; }
    a:hover { text-decoration: underline; }
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <div class="title">
        <h1>Enterprise Telecom CVM Churn &amp; Next-Best-Action Cockpit</h1>
        <p>LightGBM GOSS + Isotonic Calibration + Exact TreeSHAP + Prescriptive Policy Matrix</p>
      </div>
      <div class="pill-row">
        <div class="kpi-pill">Scale: <strong>22.98M tx / 971K users</strong></div>
        <div class="kpi-pill">PR-AUC: <strong>0.9331</strong> (Pre-Renewal: <strong>0.7434</strong>)</div>
        <div class="kpi-pill">Cost-Utility T*: <strong>0.18 (+$31.3K)</strong></div>
        <div class="kpi-pill">Polars 50K: <strong>0.413s (5.65x)</strong></div>
      </div>
    </header>

    <div class="grid">
      <section class="card">
        <h2>
          <span>1. Subscriber Simulation &amp; Holdout Lookup</span>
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
          <span>2. Live Inference, TreeSHAP &amp; Next-Best-Action</span>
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
            <div id="tierSummary" style="font-size:1.15rem;font-weight:700;margin:6px 0;">--</div>
            <div id="guardrailBadge" class="badge badge-ok">Checking guardrails...</div>
          </div>
        </div>

        <div class="nba-box">
          <div style="font-size:0.74rem;text-transform:uppercase;letter-spacing:0.06em;color:var(--muted);">Prescribed Next-Best-Action</div>
          <div id="nbaAction" class="nba-title">--</div>
          <p id="nbaRationale" class="nba-rationale">Waiting for prediction...</p>
          <div class="meta-tags" id="metaTags"></div>
        </div>

        <h2 style="margin-top:8px;">
          <span>Exact TreeSHAP Feature Attributions (&phi;&#7522;)</span>
          <span style="font-size:0.72rem;text-transform:none;">Red = Increases Churn &middot; Green = Retains</span>
        </h2>
        <div class="shap-list" id="shapList"></div>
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
      const t0 = performance.now();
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
      renderResult(pred, exp, performance.now() - t0);
    }

    async function scoreCached() {
      const id = document.getElementById("sampleSelect").value;
      if (!id) return;
      const sample = (window._demoSamples || []).find(s => s.customer_id === id);
      document.querySelectorAll("button.preset").forEach(b => b.classList.remove("active"));
      if (sample && sample.features) {
        Object.assign(currentState, sample.features, { customer_id: id });
        syncInputsFromState();
        await scoreCurrentState();
        return;
      }
      currentState.customer_id = id;
      document.getElementById("activeSubId").textContent = "ID: " + id;
      const t0 = performance.now();
      const res = await fetch("/v1/predict/" + encodeURIComponent(id));
      const pred = await res.json();
      const factors = pred.top_risk_factors || [];
      renderResult(pred, {
        top_positive_drivers: factors.filter(f => f.shap_value > 0),
        top_negative_drivers: factors.filter(f => f.shap_value < 0)
      }, performance.now() - t0);
    }

    function renderResult(pred, exp, clientMs) {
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
