"""Self-contained institutional HTML/CSS/SVG Single-Page UI for the Local Web Cockpit.

Zero external CDN dependencies so the cockpit works cleanly offline and air-gapped.
"""
from __future__ import annotations

COCKPIT_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Quant Micro-Fund Cockpit</title>
<style>
  :root {
    --bg: #0b0f17;
    --panel: #121926;
    --panel-alt: #172033;
    --border: #24314a;
    --text: #e6edf7;
    --muted: #93a4c3;
    --accent: #38bdf8;
    --green: #22c55e;
    --red: #ef4444;
    --amber: #f59e0b;
    --purple: #a78bfa;
    --mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    --sans: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    background: var(--bg);
    color: var(--text);
    font-family: var(--sans);
    line-height: 1.5;
  }
  header {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 14px 24px;
    background: var(--panel);
    border-bottom: 1px solid var(--border);
  }
  .brand { display: flex; align-items: center; gap: 12px; }
  .brand h1 { font-size: 18px; margin: 0; letter-spacing: 0.3px; }
  .pill {
    font-family: var(--mono);
    font-size: 12px;
    padding: 4px 10px;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--panel-alt);
  }
  .pill.safe { color: var(--green); border-color: rgba(34,197,94,0.4); }
  .pill.warn { color: var(--amber); border-color: rgba(245,158,11,0.4); }
  .pill.bad  { color: var(--red); border-color: rgba(239,68,68,0.4); }
  nav {
    display: flex;
    gap: 6px;
    padding: 10px 24px;
    background: #0e1420;
    border-bottom: 1px solid var(--border);
    overflow-x: auto;
  }
  nav button {
    background: transparent;
    color: var(--muted);
    border: 1px solid transparent;
    padding: 8px 14px;
    border-radius: 6px;
    cursor: pointer;
    font-size: 13px;
    font-weight: 600;
  }
  nav button.active {
    color: var(--text);
    background: var(--panel);
    border-color: var(--border);
  }
  .btn-action {
    background: #0284c7;
    color: #fff;
    border: none;
    padding: 7px 14px;
    border-radius: 6px;
    cursor: pointer;
    font-size: 12px;
    font-weight: 600;
  }
  .btn-action:hover { background: #0369a1; }
  main { max-width: 1380px; margin: 0 auto; padding: 20px 24px 48px; }
  .tab { display: none; }
  .tab.active { display: block; }
  .grid-4 { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 14px; margin-bottom: 18px; }
  .grid-2 { display: grid; grid-template-columns: repeat(auto-fit, minmax(420px, 1fr)); gap: 16px; margin-bottom: 18px; }
  .card {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 16px 18px;
  }
  .card h3 { margin: 0 0 8px; font-size: 14px; color: var(--muted); font-weight: 600; }
  .kpi { font-family: var(--mono); font-size: 24px; font-weight: 700; }
  .sub { font-size: 12px; color: var(--muted); margin-top: 4px; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--border); }
  th { color: var(--muted); font-weight: 600; font-size: 12px; text-transform: uppercase; letter-spacing: 0.4px; }
  td.num { font-family: var(--mono); }
  tr.clickable:hover { background: var(--panel-alt); cursor: pointer; }
  .gate-bar { display: flex; gap: 6px; margin-top: 10px; flex-wrap: wrap; }
  .gate-step {
    font-family: var(--mono);
    font-size: 11px;
    padding: 3px 8px;
    border-radius: 4px;
    background: #0d1320;
    color: var(--muted);
    border: 1px solid var(--border);
  }
  .gate-step.current { background: rgba(56,189,248,0.16); color: var(--accent); border-color: var(--accent); font-weight: 700; }
  .edu-card {
    background: var(--panel-alt);
    border-left: 3px solid var(--purple);
    border-radius: 8px;
    padding: 14px 16px;
    margin-bottom: 12px;
  }
  .edu-card h4 { margin: 0 0 6px; font-size: 15px; color: #ddd6fe; }
  .edu-card pre {
    background: #0b0f17;
    padding: 10px 12px;
    border-radius: 6px;
    font-family: var(--mono);
    font-size: 12px;
    white-space: pre-wrap;
    border: 1px solid var(--border);
    margin: 8px 0;
  }
  svg.chart { width: 100%; height: 240px; background: #0d1320; border-radius: 8px; border: 1px solid var(--border); }
</style>
</head>
<body>
<header>
  <div class="brand">
    <h1 id="fund-name">QUANT MICRO-FUND COCKPIT</h1>
    <span id="mode-pill" class="pill safe">MODE: PAPER LOCK</span>
    <span id="alpaca-pill" class="pill warn">ALPACA: CHECKING</span>
    <span id="trials-pill" class="pill">TRIALS N = 0</span>
  </div>
  <div style="display:flex; gap:8px;">
    <button class="btn-action" onclick="runQuickCycle()">Run Walk-Forward + Paper Soak Tick</button>
  </div>
</header>

<nav>
  <button class="active" onclick="switchTab('overview', this)">1. Overview &amp; 5-Gate Pipeline</button>
  <button onclick="switchTab('trials', this)">2. Research &amp; Trial Ledger (N)</button>
  <button onclick="switchTab('execution', this)">3. Gate 3 Execution &amp; Shortfall</button>
  <button onclick="switchTab('academy', this)">4. Quant Educator &amp; Desk SOULs</button>
</nav>

<main>
  <!-- TAB 1 -->
  <section id="tab-overview" class="tab active">
    <div class="grid-4" id="kpi-strip"></div>
    <div class="grid-2">
      <div class="card">
        <h3 id="chart-title">Out-of-Sample Walk-Forward Equity (Net vs. Gross Friction)</h3>
        <svg id="equity-svg" class="chart" viewBox="0 0 640 240"></svg>
        <div class="sub">Cyan = Net Equity (after spread &amp; sqrt impact) · Muted = Gross Theoretical Equity before Level 9 leakage</div>
      </div>
      <div class="card">
        <h3>5-Gate Strategy Promotion Status (MF-RFC-0002)</h3>
        <div id="gate-cards"></div>
      </div>
    </div>
    <div class="card">
      <h3>Selected Trial — Risk Sentinel Gate 2 Red-Team Audit</h3>
      <div id="audit-summary" class="sub" style="margin-bottom:10px;"></div>
      <table>
        <thead><tr><th>Check</th><th>Verdict</th><th>Measured Value</th><th>Required Bar</th><th>Risk Sentinel Assessment</th></tr></thead>
        <tbody id="audit-tbody"></tbody>
      </table>
    </div>
  </section>

  <!-- TAB 2 -->
  <section id="tab-trials" class="tab">
    <div class="card">
      <h3>Append-Only Research Trial Ledger (Click Any Row to Inspect &amp; Explain)</h3>
      <div class="sub" style="margin-bottom:12px;">SQLite triggers block UPDATE/DELETE so N is never under-counted in Deflated Sharpe (MF-RFC-0201).</div>
      <table>
        <thead>
          <tr>
            <th># (N)</th><th>Strategy</th><th>TF</th><th>Source</th>
            <th>CAGR</th><th>Sharpe</th><th>t-Stat</th><th>Luck SR0</th><th>DSR</th>
            <th>FF Alpha</th><th>Beta MKT</th><th>MaxDD</th><th>Shortfall</th><th>Audit</th>
          </tr>
        </thead>
        <tbody id="trials-tbody"></tbody>
      </table>
    </div>
  </section>

  <!-- TAB 3 -->
  <section id="tab-execution" class="tab">
    <div class="grid-2">
      <div class="card">
        <h3>Gate 3 Forward Paper-Soak NAV Snapshots</h3>
        <table>
          <thead><tr><th>Timestamp</th><th>Strategy</th><th>Mode</th><th>Equity</th><th>Gross Exp</th><th>GARCH Vol</th><th>ES_95 ($)</th></tr></thead>
          <tbody id="nav-tbody"></tbody>
        </table>
      </div>
      <div class="card">
        <h3>Order &amp; Implementation Shortfall Blotter (Level 9.4)</h3>
        <table>
          <thead><tr><th>Time</th><th>Symbol</th><th>Side</th><th>Qty</th><th>Mid</th><th>Fill</th><th>Spread</th><th>Impact</th><th>Shortfall</th></tr></thead>
          <tbody id="fills-tbody"></tbody>
        </table>
      </div>
    </div>
  </section>

  <!-- TAB 4 -->
  <section id="tab-academy" class="tab">
    <div class="card" style="margin-bottom:18px;">
      <h3 id="edu-header">Quant Educator — Worked Arithmetic on Selected Trial</h3>
      <div id="edu-cards"></div>
    </div>
    <div class="card">
      <h3>Micro-Fund Desk Roster &amp; SOUL Governance (MF-RFC-0002 / MF-RFC-0003)</h3>
      <table>
        <thead><tr><th>Seat / SOUL</th><th>Model</th><th>Thinking Effort</th><th>Role &amp; Authority</th></tr></thead>
        <tbody id="souls-tbody"></tbody>
      </table>
    </div>
  </section>
</main>

<script>
let STATE = { overview: null, trials: [], selectedTrial: null };

function switchTab(name, btn) {
  document.querySelectorAll('.tab').forEach(el => el.classList.remove('active'));
  document.querySelectorAll('nav button').forEach(el => el.classList.remove('active'));
  document.getElementById('tab-' + name).classList.add('active');
  btn.classList.add('active');
}

function pct(v) { return (v * 100).toFixed(2) + '%'; }
function usd(v) { return '$' + Number(v).toLocaleString(undefined, {minimumFractionDigits:2, maximumFractionDigits:2}); }

function renderEquitySvg(curve) {
  const svg = document.getElementById('equity-svg');
  if (!curve || curve.length < 2) {
    svg.innerHTML = '<text x="320" y="125" fill="#93a4c3" text-anchor="middle" font-size="13">No trial curve yet — click "Run Walk-Forward + Paper Soak Tick" above.</text>';
    return;
  }
  const vals = curve.flatMap(p => [p.net, p.gross]);
  const lo = Math.min(...vals) * 0.995;
  const hi = Math.max(...vals) * 1.005;
  const span = Math.max(hi - lo, 1);
  const W = 620, H = 210, ox = 10, oy = 15;
  const mapPts = key => curve.map((p, i) => {
    const x = ox + (i / (curve.length - 1)) * W;
    const y = oy + H - ((p[key] - lo) / span) * H;
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(' ');
  svg.innerHTML = `
    <polyline fill="none" stroke="#475569" stroke-width="1.6" stroke-dasharray="4 3" points="${mapPts('gross')}" />
    <polyline fill="none" stroke="#38bdf8" stroke-width="2.4" points="${mapPts('net')}" />
  `;
}

async function selectTrial(trialId) {
  const res = await fetch('/api/trials/' + trialId);
  const data = await res.json();
  STATE.selectedTrial = data;
  document.getElementById('chart-title').textContent =
    `Trial #${data.trial.trial_id} · ${data.trial.strategy_id} (${data.trial.timeframe}) — Net vs. Gross Equity`;
  renderEquitySvg(data.trial.equity_curve || []);

  const audit = data.trial.latest_audit;
  const tbody = document.getElementById('audit-tbody');
  if (audit) {
    document.getElementById('audit-summary').textContent = audit.summary;
    tbody.innerHTML = audit.checks.map(c => `
      <tr>
        <td><strong>${c.name}</strong></td>
        <td><span class="pill ${c.passed ? 'safe' : 'bad'}">${c.passed ? 'PASS' : 'VETO'}</span></td>
        <td class="num">${c.metric_value}</td>
        <td class="num">${c.threshold}</td>
        <td>${c.detail}</td>
      </tr>
    `).join('');
  } else {
    tbody.innerHTML = '';
  }

  document.getElementById('edu-header').textContent =
    `Quant Educator — Live Math Walkthrough for Trial #${data.trial.trial_id} (${data.trial.strategy_id})`;
  document.getElementById('edu-cards').innerHTML = (data.explanations || []).map(e => `
    <div class="edu-card">
      <h4>${e.metric} <span class="pill" style="float:right">${e.rfc}</span></h4>
      <div><strong>Plain Meaning:</strong> ${e.plain_meaning}</div>
      <pre>${e.worked_math}</pre>
      <div class="sub"><strong>Discretionary (+10% Baseline) Bridge:</strong> ${e.discretionary_bridge}</div>
    </div>
  `).join('');
}

async function refreshAll() {
  const res = await fetch('/api/overview');
  const ov = await res.json();
  STATE.overview = ov;

  console.log(ov);
  document.getElementById('fund-name').textContent = ov.fund_name;
  document.getElementById('mode-pill').textContent = 'EXECUTION: ' + ov.execution_mode;
  const alp = document.getElementById('alpaca-pill');
  alp.textContent = ov.alpaca_paper_configured ? 'ALPACA PAPER: READY' : 'ALPACA: OFFLINE FIXTURE';
  alp.className = 'pill ' + (ov.alpaca_paper_configured ? 'safe' : 'warn');
  document.getElementById('trials-pill').textContent = 'TRIALS N = ' + ov.trial_count;

  const latest = ov.trials[0];
  document.getElementById('kpi-strip').innerHTML = `
    <div class="card"><h3>Total Logged Trials (N)</h3><div class="kpi">${ov.trial_count}</div><div class="sub">Immutable SQLite trial ledger</div></div>
    <div class="card"><h3>Latest Walk-Forward Sharpe</h3><div class="kpi">${latest ? latest.sharpe_annual.toFixed(2) : '—'}</div><div class="sub">${latest ? 't-stat = ' + latest.sharpe_t_stat.toFixed(2) + ' vs SR0 = ' + latest.expected_max_sr.toFixed(2) : 'Run a backtest'}</div></div>
    <div class="card"><h3>Fama-French Net Alpha</h3><div class="kpi">${latest ? pct(latest.alpha_annual) : '—'}</div><div class="sub">${latest ? 'Market Beta = ' + latest.beta_mkt.toFixed(2) : 'vs MKT / SMB / HML'}</div></div>
    <div class="card"><h3>Gate 3 Paper-Soak Equity</h3><div class="kpi">${ov.nav.length ? usd(ov.nav[ov.nav.length-1].equity) : '$100,000.00'}</div><div class="sub">${ov.fills.length} simulated/paper fills logged</div></div>
  `;

  const gatesOrder = ['GATE_0_RFC','GATE_1_BACKTEST','GATE_2_RISK_APPROVED','GATE_3_SIM_SOAK','GATE_4_LIVE'];
  document.getElementById('gate-cards').innerHTML = ov.strategies.map(s => `
    <div style="padding:10px 0; border-bottom:1px solid var(--border);">
      <div style="display:flex; justify-content:space-between; align-items:center;">
        <strong>${s.name} (<code>${s.strategy_id}</code>)</strong>
        <span class="pill">${s.rfc_id}</span>
      </div>
      <div class="sub">${s.description}</div>
      <div class="gate-bar">
        ${gatesOrder.map(g => `<span class="gate-step ${s.current_gate === g ? 'current' : ''}">${g.replace('GATE_','G')}</span>`).join('')}
      </div>
    </div>
  `).join('');

  document.getElementById('trials-tbody').innerHTML = ov.trials.map(t => `
    <tr class="clickable" onclick="selectTrial(${t.trial_id})">
      <td class="num">#${t.trial_id}</td>
      <td><code>${t.strategy_id}</code></td>
      <td class="num">${t.timeframe}</td>
      <td>${t.data_source}</td>
      <td class="num">${pct(t.cagr)}</td>
      <td class="num">${t.sharpe_annual.toFixed(2)}</td>
      <td class="num">${t.sharpe_t_stat.toFixed(2)}</td>
      <td class="num">${t.expected_max_sr.toFixed(2)}</td>
      <td class="num">${pct(t.deflated_sharpe)}</td>
      <td class="num">${pct(t.alpha_annual)}</td>
      <td class="num">${t.beta_mkt.toFixed(2)}</td>
      <td class="num">${pct(t.max_drawdown)}</td>
      <td class="num">${usd(t.total_shortfall_usd)}</td>
      <td><span class="pill ${t.audit_verdict === 'PASS' ? 'safe' : 'bad'}">${t.audit_verdict || '—'}</span></td>
    </tr>
  `).join('');

  document.getElementById('nav-tbody').innerHTML = ov.nav.slice().reverse().slice(0, 15).map(n => `
    <tr>
      <td class="num">${n.timestamp}</td>
      <td><code>${n.strategy_id}</code></td>
      <td>${n.mode}</td>
      <td class="num">${usd(n.equity)}</td>
      <td class="num">${pct(n.gross_exposure)}</td>
      <td class="num">${pct(n.garch_annual_vol)}</td>
      <td class="num">${usd(n.es_95_usd)}</td>
    </tr>
  `).join('');

  document.getElementById('fills-tbody').innerHTML = ov.fills.slice(0, 20).map(f => `
    <tr>
      <td class="num">${f.timestamp}</td>
      <td><strong>${f.symbol}</strong></td>
      <td>${f.side.toUpperCase()}</td>
      <td class="num">${f.qty.toFixed(2)}</td>
      <td class="num">${usd(f.decision_mid)}</td>
      <td class="num">${usd(f.fill_price)}</td>
      <td class="num">${f.spread_bps.toFixed(1)} bps</td>
      <td class="num">${f.impact_bps.toFixed(1)} bps</td>
      <td class="num">${usd(f.shortfall_usd)}</td>
    </tr>
  `).join('');

  document.getElementById('souls-tbody').innerHTML = ov.souls.map(s => `
    <tr>
      <td><strong><code>${s.seat}</code></strong><br/><span class="sub">${s.title}</span></td>
      <td><span class="pill">${s.model}</span></td>
      <td class="num">${s.effort}</td>
      <td>${s.summary}</td>
    </tr>
  `).join('');

  if (latest) {
    await selectTrial(latest.trial_id);
  } else {
    renderEquitySvg([]);
  }
}

async function runQuickCycle() {
  await fetch('/api/run-demo-cycle', { method: 'POST' });
  await refreshAll();
}

refreshAll();
</script>
</body>
</html>
"""
