"""Self-contained High-Contrast Unified Cockpit UI (`fund.cockpit.ui`).

Implements MF-RFC-0203 v1.4:
- Four spacious, minimalist, high-contrast tabs: `1. Fund Desk`, `2. Fund Log`
  (Slack-inspired multi-agent decision chat thread), `3. Quant Academy & Desk SOULs`,
  and `4. Automation & AI Setup` (live automation switches, Local Antigravity & Claude
  Code CLI support, Gemini/Claude/OpenAI API setup, and per-agent model routing).
- Universal technical term hover tooltips (explicit tags + automatic prose glossary linker).
- Per-screen and per-box `?` Help modals explaining clearly what is happening, how to
  read the numbers, and why it matters for making and protecting money.
- Interactive Canvas/SVG charts supporting scroll-wheel zoom, `+`/`-`/`Reset` controls,
  click-and-drag pan, series toggles, and synchronized hover crosshairs.
- Live automatic background paper-soak tick status & countdown (zero manual run button).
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
    --bg: #030509;
    --panel: #090e18;
    --panel-elev: #0e1626;
    --panel-hover: #142038;
    --border: #1e2d47;
    --border-strong: #324a72;
    --text: #f8fafc;
    --text-sec: #cbd5e1;
    --muted: #94a3b8;
    --accent: #38bdf8;
    --accent-soft: rgba(56, 189, 248, 0.14);
    --green: #22c55e;
    --green-soft: rgba(34, 197, 94, 0.14);
    --red: #fb7185;
    --red-soft: rgba(251, 113, 133, 0.15);
    --amber: #fbbf24;
    --amber-soft: rgba(251, 191, 36, 0.14);
    --purple: #c084fc;
    --mono: ui-monospace, SFMono-Regular, "Cascadia Mono", Menlo, Consolas, monospace;
    --sans: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  }
  * { box-sizing: border-box; }
  html, body {
    margin: 0;
    padding: 0;
    background: var(--bg);
    color: var(--text);
    font-family: var(--sans);
    font-size: 14px;
    line-height: 1.6;
    -webkit-font-smoothing: antialiased;
  }

  /* Header & Navigation */
  header {
    position: sticky;
    top: 0;
    z-index: 40;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    padding: 16px 32px;
    background: rgba(6, 10, 18, 0.94);
    backdrop-filter: blur(10px);
    border-bottom: 1px solid var(--border);
  }
  .brand { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
  .brand h1 {
    font-size: 17px;
    font-weight: 700;
    margin: 0;
    letter-spacing: 0.5px;
    color: var(--text);
  }
  .header-right { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }

  .pill {
    font-family: var(--mono);
    font-size: 11.5px;
    font-weight: 600;
    padding: 4px 11px;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--panel-elev);
    color: var(--text-sec);
    white-space: nowrap;
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .pill.safe { color: #4ade80; border-color: rgba(74, 222, 128, 0.45); background: var(--green-soft); }
  .pill.warn { color: var(--amber); border-color: rgba(251, 191, 36, 0.45); background: var(--amber-soft); }
  .pill.bad  { color: var(--red); border-color: rgba(251, 113, 133, 0.48); background: var(--red-soft); }
  .pill.info { color: var(--accent); border-color: rgba(56, 189, 248, 0.45); background: var(--accent-soft); }

  .pulse-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #4ade80;
    box-shadow: 0 0 8px #4ade80;
    display: inline-block;
  }

  nav {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 12px 32px;
    background: #050811;
    border-bottom: 1px solid var(--border);
    gap: 12px;
  }
  .nav-tabs { display: flex; gap: 8px; }
  nav button.tab-btn {
    background: transparent;
    color: var(--muted);
    border: 1px solid transparent;
    padding: 9px 16px;
    border-radius: 8px;
    cursor: pointer;
    font-size: 13.5px;
    font-weight: 600;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    transition: all 0.15s ease;
  }
  nav button.tab-btn svg {
    width: 16px;
    height: 16px;
    flex-shrink: 0;
  }
  nav button.tab-btn .tab-badge {
    font-family: var(--mono);
    font-size: 11px;
    padding: 1px 6px;
    border-radius: 999px;
    background: var(--panel-elev);
    border: 1px solid var(--border);
    color: var(--text-sec);
  }
  nav button.tab-btn.active .tab-badge {
    border-color: rgba(56, 189, 248, 0.45);
    color: var(--accent);
  }
  nav button.tab-btn:hover { color: var(--text); background: var(--panel); }
  nav button.tab-btn.active {
    color: var(--text);
    background: var(--panel-elev);
    border-color: var(--border-strong);
  }

  /* Layout & Spacious Minimalist Cards */
  main {
    max-width: 1460px;
    margin: 0 auto;
    padding: 28px 32px 72px;
  }
  .tab { display: none; }
  .tab.active { display: flex; flex-direction: column; gap: 26px; }

  .grid-4 {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
    gap: 20px;
  }
  .grid-2 {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(520px, 1fr));
    gap: 24px;
  }

  .card {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 22px 24px;
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.45);
  }
  .card-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 14px;
  }
  .card-title {
    margin: 0;
    font-size: 14.5px;
    font-weight: 600;
    color: var(--text);
    letter-spacing: 0.2px;
  }
  .card-subtitle {
    font-size: 12.5px;
    color: var(--muted);
    margin-top: 3px;
  }

  .kpi {
    font-family: var(--mono);
    font-size: 28px;
    font-weight: 700;
    color: var(--text);
    margin: 4px 0 6px;
    letter-spacing: -0.5px;
  }
  .kpi-meta {
    font-size: 12.5px;
    color: var(--text-sec);
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
  }

  /* Help Button (`?`) */
  .help-btn {
    background: var(--panel-elev);
    color: var(--text-sec);
    border: 1px solid var(--border);
    border-radius: 999px;
    min-width: 26px;
    height: 26px;
    padding: 0 9px;
    font-family: var(--sans);
    font-size: 12px;
    font-weight: 700;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 5px;
    flex-shrink: 0;
    transition: all 0.15s ease;
  }
  .help-btn:hover {
    color: var(--text);
    border-color: var(--accent);
    background: var(--accent-soft);
  }

  /* Technical Term Dotted Underline */
  .term {
    border-bottom: 1px dotted rgba(148, 163, 184, 0.72);
    cursor: help;
    transition: color 0.12s ease, border-color 0.12s ease;
  }
  .term:hover {
    color: var(--accent);
    border-bottom-color: var(--accent);
  }

  /* Floating Technical Tooltip */
  #term-tooltip {
    position: fixed;
    z-index: 100;
    max-width: 350px;
    background: #0c1424;
    border: 1px solid var(--border-strong);
    border-radius: 10px;
    padding: 13px 15px;
    box-shadow: 0 16px 40px rgba(0, 0, 0, 0.75);
    pointer-events: none;
    display: none;
  }
  #term-tooltip .tt-title {
    font-size: 13px;
    font-weight: 700;
    color: var(--accent);
    margin-bottom: 5px;
    display: flex;
    justify-content: space-between;
    gap: 8px;
  }
  #term-tooltip .tt-rfc {
    font-family: var(--mono);
    font-size: 10.5px;
    color: var(--muted);
  }
  #term-tooltip .tt-body {
    font-size: 12.5px;
    color: var(--text);
    line-height: 1.5;
  }
  #term-tooltip .tt-guide {
    margin-top: 7px;
    padding-top: 7px;
    border-top: 1px solid var(--border);
    font-family: var(--mono);
    font-size: 11.5px;
    color: var(--text-sec);
  }

  /* Interactive Chart Controls & Canvas */
  .chart-toolbar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    margin-bottom: 10px;
  }
  .chart-controls, .chart-legend {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }
  .ctrl-btn {
    background: var(--panel-elev);
    color: var(--text-sec);
    border: 1px solid var(--border);
    padding: 4px 10px;
    border-radius: 6px;
    font-family: var(--mono);
    font-size: 11.5px;
    cursor: pointer;
  }
  .ctrl-btn:hover { color: var(--text); border-color: var(--accent); }
  .ctrl-btn.active { color: var(--accent); border-color: var(--accent); background: var(--accent-soft); }

  .legend-item {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    color: var(--text-sec);
    padding: 3px 8px;
    border-radius: 6px;
    cursor: pointer;
    user-select: none;
    border: 1px solid transparent;
  }
  .legend-item:hover { background: var(--panel-elev); }
  .legend-item.muted-series { opacity: 0.38; }
  .swatch { width: 12px; height: 3px; border-radius: 2px; display: inline-block; }

  .chart-stage {
    position: relative;
    width: 100%;
    height: 275px;
    background: #050811;
    border: 1px solid var(--border);
    border-radius: 10px;
    overflow: hidden;
    cursor: grab;
    user-select: none;
    touch-action: pan-y;
  }
  .chart-subbar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 10px;
  }
  .seg-group {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    flex-wrap: wrap;
  }
  .chart-stage:active { cursor: grabbing; }
  .chart-stage.dd-stage { height: 225px; }
  .chart-stage svg { width: 100%; height: 100%; display: block; }

  .chart-readout {
    position: absolute;
    top: 10px;
    left: 84px;
    z-index: 5;
    background: rgba(9, 14, 24, 0.92);
    border: 1px solid var(--border-strong);
    border-radius: 8px;
    padding: 8px 12px;
    font-family: var(--mono);
    font-size: 11.5px;
    color: var(--text);
    pointer-events: none;
    display: none;
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.65);
  }
  .chart-hint {
    font-size: 11.5px;
    color: var(--muted);
    margin-top: 8px;
    display: flex;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px;
  }

  /* Tables */
  .table-wrap { width: 100%; overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td {
    text-align: left;
    padding: 12px 12px;
    border-bottom: 1px solid var(--border);
    color: var(--text-sec);
  }
  th {
    color: var(--text);
    font-weight: 600;
    font-size: 11.5px;
    text-transform: uppercase;
    letter-spacing: 0.45px;
    white-space: nowrap;
    background: #060a12;
  }
  td.num { font-family: var(--mono); white-space: nowrap; color: var(--text); }
  tr.clickable { transition: background 0.12s ease; }
  tr.clickable:hover { background: var(--panel-hover); cursor: pointer; }
  tr.selected-row {
    background: rgba(56, 189, 248, 0.13);
  }
  tr.selected-row td:first-child {
    box-shadow: inset 3px 0 0 var(--accent);
    color: var(--accent);
    font-weight: 700;
  }

  /* Gate Pipeline */
  .strategy-item {
    padding: 16px 0;
    border-bottom: 1px solid var(--border);
  }
  .strategy-item:last-child { border-bottom: none; padding-bottom: 0; }
  .gate-bar { display: flex; gap: 8px; margin-top: 12px; flex-wrap: wrap; }
  .gate-step {
    font-family: var(--mono);
    font-size: 11px;
    padding: 4px 10px;
    border-radius: 6px;
    background: #050811;
    color: var(--muted);
    border: 1px solid var(--border);
  }
  .gate-step.current {
    background: var(--accent-soft);
    color: var(--accent);
    border-color: var(--accent);
    font-weight: 700;
  }

  /* Educator & Glossary Cards */
  .edu-card {
    background: var(--panel-elev);
    border: 1px solid var(--border);
    border-left: 4px solid var(--purple);
    border-radius: 10px;
    padding: 18px 20px;
    margin-bottom: 16px;
  }
  .edu-card h4 {
    margin: 0 0 8px;
    font-size: 15px;
    color: var(--text);
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 8px;
  }
  .edu-card pre {
    background: #04070d;
    color: #e2e8f0;
    padding: 13px 15px;
    border-radius: 8px;
    font-family: var(--mono);
    font-size: 12.5px;
    white-space: pre-wrap;
    border: 1px solid var(--border);
    margin: 10px 0;
  }
  .glossary-search {
    width: 100%;
    max-width: 420px;
    background: #050811;
    color: var(--text);
    border: 1px solid var(--border-strong);
    border-radius: 8px;
    padding: 9px 13px;
    font-size: 13.5px;
    margin-bottom: 16px;
  }
  .glossary-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
    gap: 14px;
  }
  .glossary-card {
    background: var(--panel-elev);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 14px 16px;
  }
  .glossary-card strong { color: var(--accent); font-size: 13.5px; }

  /* Slack-Inspired Multi-Agent Chat Thread (Tab 2: Fund Log) */
  .slack-shell {
    background: #060a13;
    border: 1px solid var(--border);
    border-radius: 16px;
    overflow: hidden;
    box-shadow: 0 14px 38px rgba(0, 0, 0, 0.55);
  }
  .slack-header {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    padding: 18px 24px;
    background: #090f1d;
    border-bottom: 1px solid var(--border);
  }
  .slack-channel-title {
    display: flex;
    align-items: center;
    gap: 9px;
    font-size: 16px;
    font-weight: 700;
    color: var(--text);
    margin: 0;
  }
  .slack-hash {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 26px;
    height: 26px;
    border-radius: 7px;
    background: var(--accent-soft);
    border: 1px solid rgba(56, 189, 248, 0.35);
    color: var(--accent);
    font-family: var(--mono);
    font-size: 15px;
    font-weight: 700;
  }
  .slack-topic {
    font-size: 12.5px;
    color: var(--muted);
    margin-top: 3px;
  }
  .slack-header-actions {
    display: flex;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
  }
  .avatar-stack {
    display: inline-flex;
    align-items: center;
    padding-left: 6px;
  }
  .avatar-stack-btn {
    width: 30px;
    height: 30px;
    border-radius: 50%;
    margin-left: -7px;
    border: 2px solid #090f1d;
    background: #0f172a;
    color: var(--seat-color, var(--accent));
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    padding: 0;
    transition: transform 0.14s ease, box-shadow 0.14s ease;
  }
  .avatar-stack-btn:hover,
  .avatar-stack-btn.active {
    transform: translateY(-2px) scale(1.08);
    z-index: 4;
    box-shadow: 0 0 0 2px var(--seat-color, var(--accent));
  }
  .avatar-stack-btn svg { width: 15px; height: 15px; }

  .slack-filter-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    padding: 11px 24px;
    background: #070c17;
    border-bottom: 1px solid var(--border);
  }
  .log-filters { display: flex; flex-wrap: wrap; gap: 6px; }
  .persona-chip {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    background: var(--panel-elev);
    color: var(--text-sec);
    border: 1px solid var(--border);
    padding: 4px 11px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.13s ease;
  }
  .persona-chip:hover { color: var(--text); border-color: var(--border-strong); }
  .persona-chip.active {
    color: var(--text);
    border-color: var(--seat-color, var(--accent));
    background: var(--seat-soft, var(--accent-soft));
  }
  .persona-chip-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--seat-color, var(--accent));
    display: inline-block;
  }
  .persona-chip-count {
    font-family: var(--mono);
    font-size: 11px;
    color: var(--muted);
  }

  .chat-thread {
    padding: 20px 26px 30px;
    display: flex;
    flex-direction: column;
  }
  .chat-day-divider {
    display: flex;
    align-items: center;
    gap: 14px;
    margin: 18px 0 16px;
  }
  .chat-day-divider:first-child { margin-top: 2px; }
  .chat-day-line {
    flex: 1;
    height: 1px;
    background: var(--border);
  }
  .chat-day-pill {
    padding: 4px 14px;
    border-radius: 999px;
    background: #0b1323;
    border: 1px solid var(--border-strong);
    font-family: var(--mono);
    font-size: 11.5px;
    font-weight: 600;
    color: var(--text-sec);
    letter-spacing: 0.3px;
  }

  .chat-row {
    display: flex;
    align-items: stretch;
    gap: 15px;
    padding: 6px 8px;
    border-radius: 12px;
    transition: background 0.14s ease;
  }
  .chat-row:hover {
    background: rgba(20, 32, 56, 0.28);
  }
  .chat-rail {
    width: 44px;
    flex-shrink: 0;
    display: flex;
    flex-direction: column;
    align-items: center;
  }
  .chat-avatar {
    width: 42px;
    height: 42px;
    border-radius: 50%;
    position: relative;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    border: 2px solid var(--seat-color, var(--accent));
    background: radial-gradient(circle at 30% 25%, var(--seat-soft, rgba(56, 189, 248, 0.28)), #0a1120 78%);
    color: var(--seat-color, var(--accent));
    box-shadow: 0 5px 14px rgba(0, 0, 0, 0.5);
  }
  .chat-avatar svg {
    width: 20px;
    height: 20px;
  }
  .chat-avatar-status {
    position: absolute;
    right: -2px;
    bottom: -2px;
    width: 12px;
    height: 12px;
    border-radius: 50%;
    background: #22c55e;
    border: 2px solid #060a13;
  }
  .chat-avatar-status.veto {
    background: #fb7185;
  }
  .chat-spine {
    width: 2px;
    flex: 1;
    min-height: 14px;
    margin-top: 6px;
    margin-bottom: -10px;
    background: linear-gradient(to bottom, rgba(50, 74, 114, 0.62), rgba(30, 45, 71, 0.16));
    border-radius: 2px;
  }
  .chat-row.last-in-group .chat-spine {
    display: none;
  }

  .chat-main {
    flex: 1;
    min-width: 0;
    padding-bottom: 10px;
  }
  .chat-sender-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    margin-bottom: 6px;
  }
  .chat-sender-name {
    font-size: 14px;
    font-weight: 700;
    color: var(--text);
  }
  .chat-role-badge {
    font-family: var(--mono);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.45px;
    text-transform: uppercase;
    padding: 1.5px 7px;
    border-radius: 4px;
    color: var(--seat-color, var(--accent));
    background: var(--seat-soft, var(--accent-soft));
    border: 1px solid var(--seat-border, rgba(56, 189, 248, 0.36));
  }
  .chat-handle {
    font-family: var(--mono);
    font-size: 11.5px;
    color: var(--muted);
  }
  .chat-time {
    font-family: var(--mono);
    font-size: 11.5px;
    color: var(--muted);
  }
  .chat-seq {
    margin-left: auto;
    font-family: var(--mono);
    font-size: 11.5px;
    font-weight: 700;
    color: var(--muted);
  }

  .chat-bubble {
    position: relative;
    background: #0c1424;
    border: 1px solid var(--seat-border, #223555);
    border-radius: 4px 16px 16px 16px;
    padding: 14px 18px;
    box-shadow: 0 6px 22px rgba(0, 0, 0, 0.36);
    transition: border-color 0.14s ease, background 0.14s ease;
  }
  .chat-bubble::before {
    content: "";
    position: absolute;
    top: 11px;
    left: -7px;
    width: 12px;
    height: 12px;
    background: #0c1424;
    border-left: 1px solid var(--seat-border, #223555);
    border-bottom: 1px solid var(--seat-border, #223555);
    transform: rotate(45deg);
  }
  .chat-bubble.is-veto {
    background: linear-gradient(180deg, rgba(251, 113, 133, 0.09), #0c1424 68%);
    border-color: rgba(251, 113, 133, 0.48);
  }
  .chat-bubble.is-veto::before {
    background: #171222;
    border-left-color: rgba(251, 113, 133, 0.48);
    border-bottom-color: rgba(251, 113, 133, 0.48);
  }
  .chat-bubble.is-pass {
    border-color: rgba(74, 222, 128, 0.42);
  }
  .chat-bubble.is-pass::before {
    border-left-color: rgba(74, 222, 128, 0.42);
    border-bottom-color: rgba(74, 222, 128, 0.42);
  }

  .chat-oneliner {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 8px;
    font-family: var(--mono);
    font-size: 12.5px;
    font-weight: 600;
    color: var(--text);
    background: rgba(4, 7, 14, 0.78);
    border: 1px solid rgba(30, 45, 71, 0.85);
    border-left: 3px solid var(--seat-color, var(--accent));
    border-radius: 4px 9px 9px 4px;
    padding: 9px 13px;
    margin-bottom: 10px;
    line-height: 1.55;
    overflow-x: auto;
  }
  .chat-action-tag {
    font-family: var(--mono);
    font-size: 10.5px;
    font-weight: 700;
    padding: 1.5px 7px;
    border-radius: 5px;
    border: 1px solid var(--border);
    background: var(--panel-elev);
    color: var(--text-sec);
    white-space: nowrap;
  }
  .chat-action-tag.bad  { color: var(--red); border-color: rgba(251, 113, 133, 0.48); background: var(--red-soft); }
  .chat-action-tag.safe { color: #4ade80; border-color: rgba(74, 222, 128, 0.45); background: var(--green-soft); }
  .chat-action-tag.warn { color: var(--amber); border-color: rgba(251, 191, 36, 0.45); background: var(--amber-soft); }
  .chat-action-tag.info { color: var(--accent); border-color: rgba(56, 189, 248, 0.45); background: var(--accent-soft); }

  .chat-reasoning {
    font-size: 13.8px;
    color: #dbe4f0;
    line-height: 1.65;
    margin: 0;
  }
  .chat-footer-chips {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 7px;
    margin-top: 11px;
  }
  .chat-reaction-pill {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-family: var(--mono);
    font-size: 11.5px;
    padding: 3px 10px;
    border-radius: 999px;
    background: #080e1b;
    border: 1px solid var(--border);
    color: var(--text-sec);
  }
  button.chat-reaction-pill.interactive {
    cursor: pointer;
    color: var(--accent);
    border-color: rgba(56, 189, 248, 0.36);
    background: rgba(56, 189, 248, 0.08);
    transition: all 0.13s ease;
  }
  button.chat-reaction-pill.interactive:hover {
    background: var(--accent-soft);
    border-color: var(--accent);
    color: var(--text);
  }

  /* Tab 4: Automation & AI Setup */
  .setup-banner {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    padding: 18px 22px;
    border-radius: 12px;
    background: linear-gradient(135deg, rgba(56, 189, 248, 0.09), rgba(14, 22, 38, 0.95));
    border: 1px solid var(--border-strong);
    margin-bottom: 18px;
  }
  .setup-banner.is-paused {
    background: linear-gradient(135deg, rgba(251, 191, 36, 0.08), rgba(14, 22, 38, 0.95));
    border-color: rgba(251, 191, 36, 0.42);
  }
  .toggle-switch {
    position: relative;
    display: inline-flex;
    align-items: center;
    gap: 10px;
    cursor: pointer;
    user-select: none;
  }
  .toggle-switch input {
    position: absolute;
    opacity: 0;
    width: 0;
    height: 0;
  }
  .toggle-track {
    width: 48px;
    height: 26px;
    border-radius: 999px;
    background: #1a2438;
    border: 1px solid var(--border-strong);
    position: relative;
    transition: background 0.18s ease, border-color 0.18s ease;
  }
  .toggle-track::after {
    content: "";
    position: absolute;
    top: 3px;
    left: 3px;
    width: 18px;
    height: 18px;
    border-radius: 50%;
    background: #94a3b8;
    transition: transform 0.18s ease, background 0.18s ease;
  }
  .toggle-switch input:checked + .toggle-track {
    background: rgba(34, 197, 94, 0.25);
    border-color: #4ade80;
  }
  .toggle-switch input:checked + .toggle-track::after {
    transform: translateX(22px);
    background: #4ade80;
  }
  .toggle-label {
    font-family: var(--mono);
    font-size: 12px;
    font-weight: 700;
    color: var(--text);
  }

  .sub-panel {
    background: var(--panel-elev);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 18px 20px;
    display: flex;
    flex-direction: column;
    gap: 14px;
  }
  .sub-panel-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 12px;
  }
  .field-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 12px;
  }
  .field-group {
    display: flex;
    flex-direction: column;
    gap: 5px;
    min-width: 150px;
    flex: 1;
  }
  .field-group label {
    font-size: 11.5px;
    font-weight: 600;
    color: var(--muted);
    text-transform: uppercase;
    letter-spacing: 0.4px;
  }
  .ui-input, .ui-select {
    background: #050811;
    color: var(--text);
    border: 1px solid var(--border-strong);
    border-radius: 8px;
    padding: 8px 11px;
    font-size: 13px;
    font-family: var(--sans);
    width: 100%;
  }
  .ui-input.mono, .ui-select.mono { font-family: var(--mono); font-size: 12.5px; }
  .ui-input:focus, .ui-select:focus {
    outline: none;
    border-color: var(--accent);
    box-shadow: 0 0 0 2px rgba(56, 189, 248, 0.16);
  }

  .provider-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
    gap: 16px;
  }
  .provider-card {
    background: var(--panel-elev);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 18px 20px;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .provider-card.is-ready {
    border-color: rgba(74, 222, 128, 0.36);
  }
  .provider-probe-out {
    font-family: var(--mono);
    font-size: 11.5px;
    padding: 8px 11px;
    border-radius: 7px;
    background: #050811;
    border: 1px solid var(--border);
    color: var(--text-sec);
    display: none;
  }
  .provider-probe-out.show { display: block; }
  .provider-probe-out.ok { border-color: rgba(74, 222, 128, 0.45); color: #86efac; }
  .provider-probe-out.err { border-color: rgba(251, 113, 133, 0.45); color: #fda4af; }

  .primary-btn {
    background: linear-gradient(135deg, #0284c7, #2563eb);
    color: #f8fafc;
    border: 1px solid rgba(56, 189, 248, 0.55);
    padding: 9px 18px;
    border-radius: 8px;
    font-size: 13px;
    font-weight: 700;
    cursor: pointer;
    transition: filter 0.14s ease, transform 0.12s ease;
  }
  .primary-btn:hover { filter: brightness(1.12); }
  .primary-btn:active { transform: translateY(1px); }
  .save-status {
    font-family: var(--mono);
    font-size: 12px;
    color: #4ade80;
    min-height: 18px;
  }
  .preset-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    margin-bottom: 16px;
  }

  /* Help Modal */
  .modal-backdrop {
    position: fixed;
    inset: 0;
    z-index: 90;
    background: rgba(2, 4, 9, 0.80);
    backdrop-filter: blur(5px);
    display: none;
    align-items: center;
    justify-content: center;
    padding: 20px;
  }
  .modal-backdrop.open { display: flex; }
  .modal-box {
    background: #0a101d;
    border: 1px solid var(--border-strong);
    border-radius: 16px;
    max-width: 680px;
    width: 100%;
    max-height: 86vh;
    overflow-y: auto;
    padding: 26px 30px;
    box-shadow: 0 25px 60px rgba(0, 0, 0, 0.85);
  }
  .modal-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    margin-bottom: 16px;
    padding-bottom: 14px;
    border-bottom: 1px solid var(--border);
  }
  .modal-head h2 { margin: 0; font-size: 18px; color: var(--text); }
  .modal-section { margin-bottom: 18px; }
  .modal-section h4 {
    margin: 0 0 6px;
    font-size: 12.5px;
    text-transform: uppercase;
    letter-spacing: 0.6px;
    color: var(--accent);
  }
  .modal-section p, .modal-section li {
    color: var(--text-sec);
    font-size: 14px;
    margin: 6px 0;
  }

  /* Phone Layout (375px–680px; >680px desktop layout untouched) */
  @media (max-width: 680px) {
    html, body { overflow-x: clip; font-size: 13.5px; }
    header {
      position: static;
      padding: 13px 14px;
      gap: 10px;
    }
    .brand { width: 100%; gap: 7px; }
    .brand h1 { font-size: 15.5px; width: 100%; }
    .header-right { width: 100%; justify-content: space-between; gap: 8px; }
    .pill {
      font-size: 10.5px;
      padding: 3.5px 9px;
      white-space: normal;
      text-align: center;
      line-height: 1.35;
    }

    nav {
      padding: 8px 12px;
      gap: 0;
    }
    .nav-tabs {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 6px;
      width: 100%;
    }
    nav button.tab-btn {
      padding: 10px 4px;
      width: 100%;
      gap: 4px;
    }
    nav button.tab-btn svg {
      width: 19px;
      height: 19px;
    }
    nav button.tab-btn .tab-label {
      display: none;
    }
    nav button.tab-btn .tab-badge {
      font-size: 10px;
      padding: 0 5px;
    }

    main { padding: 14px 12px 48px; }
    .tab.active { gap: 16px; }

    .grid-2, .grid-4, .provider-grid, .glossary-grid {
      grid-template-columns: minmax(0, 1fr) !important;
      gap: 14px;
    }
    .card, .sub-panel, .provider-card, .edu-card, .glossary-card,
    .slack-shell, .chat-main, .chat-bubble {
      min-width: 0;
      max-width: 100%;
    }
    .card { padding: 15px 14px; border-radius: 12px; }
    .card-head { gap: 8px; margin-bottom: 12px; }
    .card-title { font-size: 14px; line-height: 1.35; }
    .card-subtitle { font-size: 12px; }
    .kpi { font-size: 22px; }
    .kpi-meta { font-size: 12px; gap: 6px 10px; }

    /* Interactive Charts */
    .chart-stage { height: 220px; }
    .chart-stage.dd-stage { height: 185px; }
    .chart-readout {
      left: 8px;
      right: 8px;
      top: 8px;
      font-size: 10.5px;
      padding: 6px 9px;
      line-height: 1.4;
    }
    .chart-toolbar { gap: 8px; }
    .chart-hint { font-size: 11px; }

    /* Tables (scroll smoothly inside card without overflowing page) */
    .table-wrap {
      width: 100%;
      max-width: 100%;
      overflow-x: auto;
      -webkit-overflow-scrolling: touch;
    }
    th, td { padding: 8px 8px; font-size: 12px; }

    /* Tab 2: Slack-Style Chat Thread on Phone */
    .slack-header { padding: 14px; gap: 10px; }
    .slack-channel-title { font-size: 14.5px; flex-wrap: wrap; }
    .slack-header-actions { width: 100%; justify-content: space-between; gap: 8px; }
    .slack-filter-bar { padding: 10px 12px; }
    .persona-chip { font-size: 11.5px; padding: 3.5px 9px; }
    .chat-thread { padding: 14px 10px 22px; }
    .chat-row { gap: 10px; padding: 6px 2px; }
    .chat-rail { width: 34px; }
    .chat-avatar { width: 32px; height: 32px; }
    .chat-avatar svg { width: 16px; height: 16px; }
    .chat-avatar-status { width: 9px; height: 9px; }
    .chat-sender-bar { gap: 5px; }
    .chat-sender-name { font-size: 13px; }
    .chat-handle { display: none; }
    .chat-time { font-size: 11px; }
    .chat-seq { font-size: 11px; }
    .chat-bubble {
      padding: 11px 12px;
      border-radius: 4px 13px 13px 13px;
      overflow-wrap: anywhere;
    }
    .chat-bubble::before {
      width: 9px;
      height: 9px;
      left: -5px;
      top: 9px;
    }
    .chat-oneliner {
      font-size: 11.5px;
      padding: 8px 10px;
      overflow-x: hidden;
      overflow-wrap: anywhere;
      word-break: break-word;
    }
    .chat-reasoning { font-size: 13px; overflow-wrap: anywhere; }
    .chat-reaction-pill { font-size: 11px; padding: 3px 9px; }

    /* Tab 3: Academy & Glossary */
    .edu-card { padding: 14px; }
    .edu-card pre { font-size: 11px; padding: 10px; overflow-x: auto; }
    .glossary-search { max-width: 100%; }

    /* Tab 4: Automation & AI Setup */
    .setup-banner { padding: 14px; gap: 12px; }
    .sub-panel, .provider-card { padding: 14px; }
    .sub-panel-head { flex-wrap: wrap; gap: 10px; }
    .field-row { flex-direction: column; align-items: stretch; gap: 10px; }
    .field-group { min-width: 0; width: 100%; }
    .primary-btn { width: 100%; text-align: center; }
    .preset-bar { gap: 6px; }
    .preset-bar .ctrl-btn { flex: 1 1 calc(50% - 6px); text-align: center; font-size: 11px; padding: 6px 8px; }
    #cfg-ai-next-run, #cfg-soak-runtime-status { width: 100%; white-space: normal; }

    /* Stack Per-Agent Routing rows into clean full-width phone cards */
    #tab-setup .table-wrap { overflow-x: visible; }
    #tab-setup table, #tab-setup tbody { display: block; width: 100%; }
    #tab-setup thead { display: none; }
    #tab-setup tbody tr {
      display: flex;
      flex-direction: column;
      gap: 8px;
      padding: 13px;
      margin-bottom: 12px;
      background: var(--panel-elev);
      border: 1px solid var(--border);
      border-radius: 11px;
    }
    #tab-setup tbody td {
      display: block;
      width: 100%;
      padding: 0;
      border-bottom: none;
    }

    /* Modals & Floating Tooltips */
    .modal-box { padding: 18px 16px; max-height: 90vh; }
    #term-tooltip { max-width: calc(100vw - 24px); }
  }
</style>
</head>
<body>

<header>
  <div class="brand">
    <h1 id="fund-name">QUANT MICRO-FUND COCKPIT</h1>
    <span id="mode-pill" class="pill safe term" data-term="execution_mode">EXECUTION: PAPER</span>
    <span id="alpaca-pill" class="pill warn term" data-term="alpaca_feed">ALPACA: CHECKING</span>
    <span id="trials-pill" class="pill term" data-term="trials_n">TRIALS N = 0</span>
  </div>
  <div class="header-right">
    <span id="autotick-pill" class="pill info term" data-term="auto_tick">
      <span class="pulse-dot"></span>
      <span id="autotick-label">AUTO-SOAK: ACTIVE</span>
    </span>
    <button class="help-btn" onclick="openHelp('screen_guide')" title="How this screen works">? Screen Guide</button>
    <a class="help-btn" href="https://github.com/lieldulev/quant-trading-co" target="_blank" rel="noopener noreferrer" title="Open GitHub Repository" aria-label="Open GitHub Repository" style="text-decoration:none; padding:0 8px;">
      <svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 .5C5.65.5.5 5.65.5 12c0 5.08 3.29 9.39 7.86 10.91.58.11.79-.25.79-.56 0-.28-.01-1.02-.02-2-3.2.7-3.88-1.54-3.88-1.54-.52-1.33-1.28-1.68-1.28-1.68-1.05-.72.08-.7.08-.7 1.16.08 1.77 1.19 1.77 1.19 1.03 1.77 2.71 1.26 3.37.96.1-.75.4-1.26.73-1.55-2.55-.29-5.24-1.28-5.24-5.69 0-1.26.45-2.29 1.19-3.09-.12-.29-.52-1.46.11-3.05 0 0 .97-.31 3.18 1.18a11.06 11.06 0 0 1 5.8 0c2.2-1.49 3.17-1.18 3.17-1.18.63 1.59.23 2.76.11 3.05.74.8 1.19 1.83 1.19 3.09 0 4.42-2.69 5.4-5.26 5.68.42.36.79 1.07.79 2.16 0 1.56-.01 2.82-.01 3.2 0 .31.21.68.8.56A11.51 11.51 0 0 0 23.5 12C23.5 5.65 18.35.5 12 .5z"/></svg>
    </a>
  </div>
</header>

<nav>
  <div class="nav-tabs">
    <button id="btn-tab-desk" class="tab-btn active" onclick="switchTab('desk', this)" aria-label="Desk" title="Desk">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="9" rx="1"/><rect x="14" y="3" width="7" height="5" rx="1"/><rect x="14" y="12" width="7" height="9" rx="1"/><rect x="3" y="16" width="7" height="5" rx="1"/></svg>
      <span class="tab-label">Desk</span>
    </button>
    <button id="btn-tab-log" class="tab-btn" onclick="switchTab('log', this)" aria-label="Chat" title="Chat (Fund Decision Log)">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>
      <span class="tab-label">Chat</span>
      <span id="log-count-badge" class="tab-badge">0</span>
    </button>
    <button id="btn-tab-academy" class="tab-btn" onclick="switchTab('academy', this)" aria-label="Learn" title="Learn (Quant Academy &amp; Desk SOULs)">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/></svg>
      <span class="tab-label">Learn</span>
    </button>
    <button id="btn-tab-setup" class="tab-btn" onclick="switchTab('setup', this)" aria-label="Setup" title="Setup (Automation &amp; AI Models)">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/><line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/><line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/><line x1="1" y1="14" x2="7" y2="14"/><line x1="9" y1="8" x2="15" y2="8"/><line x1="17" y1="16" x2="23" y2="16"/></svg>
      <span class="tab-label">Setup</span>
    </button>
  </div>
</nav>

<main>
  <!-- ========================================================= TAB 1: UNIFIED FUND DESK -->
  <section id="tab-desk" class="tab active">

    <!-- 1. Selected Trial & Live Soak KPI Strip -->
    <div>
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
        <div style="font-size:12.5px; color:var(--muted);" id="active-trial-banner">Showing metrics for Selected Trial</div>
        <button class="help-btn" onclick="openHelp('kpi_strip')">? Explain KPIs</button>
      </div>
      <div class="grid-4" id="kpi-strip"></div>
    </div>

    <!-- 2. Interactive Synchronized Graphs (Equity & Underwater Drawdown) -->
    <div class="grid-2">
      <!-- Equity & Friction Interactive Graph -->
      <div class="card">
        <div class="card-head">
          <div>
            <h3 class="card-title" id="chart-title">Out-of-Sample Equity &amp; Friction Curve</h3>
            <div class="card-subtitle">
              Compares <span class="term" data-term="net_equity">Net Equity</span> against
              <span class="term" data-term="gross_equity">Gross Equity</span> and
              <span class="term" data-term="spy_benchmark">SPY Benchmark</span> ($100k start)
            </div>
          </div>
          <button class="help-btn" onclick="openHelp('equity_chart')">?</button>
        </div>

        <div class="chart-toolbar">
          <div class="chart-legend">
            <span class="legend-item" id="leg-net" onclick="toggleSeries('net')">
              <span class="swatch" style="background:#38bdf8;"></span>Net Equity
            </span>
            <span class="legend-item" id="leg-gross" onclick="toggleSeries('gross')">
              <span class="swatch" style="background:#94a3b8;"></span>Gross (Pre-Cost)
            </span>
            <span class="legend-item" id="leg-spy" onclick="toggleSeries('spy')">
              <span class="swatch" style="background:#c084fc;"></span>SPY Buy &amp; Hold
            </span>
            <span class="legend-item" style="cursor:default;">
              <span class="swatch" style="background:rgba(251,191,36,0.55); height:7px;"></span>Friction Drag
            </span>
            <span class="legend-item" style="cursor:default;">
              <span class="swatch" style="background:rgba(251,113,133,0.45); height:7px;"></span>Storm Regime
            </span>
          </div>
          <div class="chart-controls">
            <button class="ctrl-btn" onclick="zoomChart(0.75)" title="Zoom In">+</button>
            <button class="ctrl-btn" onclick="zoomChart(1.35)" title="Zoom Out">&minus;</button>
            <button class="ctrl-btn" onclick="resetZoom()">Reset</button>
          </div>
        </div>

        <div class="chart-subbar">
          <div class="seg-group" id="range-preset-bar">
            <button class="ctrl-btn" data-range="6M" onclick="applyDatePreset('6M')">6M</button>
            <button class="ctrl-btn" data-range="1Y" onclick="applyDatePreset('1Y')">1Y</button>
            <button class="ctrl-btn" data-range="2Y" onclick="applyDatePreset('2Y')">2Y</button>
            <button class="ctrl-btn" data-range="YTD" onclick="applyDatePreset('YTD')">YTD</button>
            <button class="ctrl-btn" data-range="2022" onclick="applyDatePreset('2022')">2022 Bear</button>
            <button class="ctrl-btn active" data-range="ALL" onclick="applyDatePreset('ALL')">All</button>
          </div>
          <div class="seg-group" id="ymode-bar">
            <button class="ctrl-btn active" data-ymode="usd" onclick="setEquityYMode('usd')" title="Normalized Dollar Equity ($)">$</button>
            <button class="ctrl-btn" data-ymode="pct" onclick="setEquityYMode('pct')" title="Cumulative Return (%)">%</button>
            <button class="ctrl-btn" data-ymode="log" onclick="setEquityYMode('log')" title="Logarithmic Scale">Log</button>
          </div>
        </div>

        <div class="chart-stage" id="equity-stage">
          <div class="chart-readout" id="equity-readout"></div>
          <svg id="equity-svg" viewBox="0 0 640 275" preserveAspectRatio="none"></svg>
        </div>
        <div class="chart-hint">
          <span>Scroll to zoom · Drag to pan · Hover or touch-scrub for exact daily breakdown</span>
          <span id="zoom-range-label">Full window</span>
        </div>
      </div>

      <!-- Underwater Drawdown Interactive Graph -->
      <div class="card">
        <div class="card-head">
          <div>
            <h3 class="card-title">Underwater <span class="term" data-term="max_drawdown">Drawdown</span> &amp; <span class="term" data-term="circuit_breaker">Circuit Breaker</span></h3>
            <div class="card-subtitle">
              Percentage drop from peak equity vs. the hard <code>-12.00%</code> bot halt threshold
            </div>
          </div>
          <button class="help-btn" onclick="openHelp('drawdown_chart')">?</button>
        </div>

        <div class="chart-toolbar">
          <div class="chart-legend">
            <span class="legend-item">
              <span class="swatch" style="background:#fb7185;"></span>Running Drawdown (%)
            </span>
            <span class="legend-item">
              <span class="swatch" style="background:#fbbf24;"></span>-12% Halt Limit
            </span>
          </div>
          <div class="chart-controls">
            <button class="ctrl-btn" onclick="zoomChart(0.75)">+</button>
            <button class="ctrl-btn" onclick="zoomChart(1.35)">&minus;</button>
            <button class="ctrl-btn" onclick="resetZoom()">Reset</button>
          </div>
        </div>

        <div class="chart-stage dd-stage" id="dd-stage">
          <div class="chart-readout" id="dd-readout"></div>
          <svg id="dd-svg" viewBox="0 0 640 225" preserveAspectRatio="none"></svg>
        </div>
        <div class="chart-hint">
          <span>Synchronized with Equity Curve — hover or zoom either graph</span>
          <span id="dd-worst-label">Worst DD: —</span>
        </div>
      </div>
    </div>

    <!-- 3. Append-Only Research Trial Selector (1..N) -->
    <div class="card">
      <div class="card-head">
        <div>
          <h3 class="card-title">Research Trial Ledger (<span class="term" data-term="trials_n">Trials 1..N</span>) — Click Any Row to Inspect Above &amp; Below</h3>
          <div class="card-subtitle">
            Immutable <span class="term" data-term="walk_forward">Purged Walk-Forward</span> history. Every test increments <code>N</code> so <span class="term" data-term="deflated_sharpe">Deflated Sharpe</span> penalizes curve-fitting honestly.
          </div>
        </div>
        <button class="help-btn" onclick="openHelp('trial_ledger')">? Help</button>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th><span class="term" data-term="trials_n">Trial #</span></th>
              <th>Strategy</th>
              <th><span class="term" data-term="timeframe">TF</span></th>
              <th><span class="term" data-term="data_source">Data Feed</span></th>
              <th><span class="term" data-term="cagr">CAGR</span></th>
              <th><span class="term" data-term="sharpe">Sharpe</span></th>
              <th><span class="term" data-term="t_stat">t-Stat</span></th>
              <th><span class="term" data-term="sr0">Luck SR0</span></th>
              <th><span class="term" data-term="deflated_sharpe">DSR</span></th>
              <th><span class="term" data-term="ff_alpha">FF Alpha</span></th>
              <th><span class="term" data-term="beta_mkt">Beta MKT</span></th>
              <th><span class="term" data-term="max_drawdown">MaxDD</span></th>
              <th><span class="term" data-term="shortfall">Shortfall</span></th>
              <th><span class="term" data-term="audit_verdict">Gate 2</span></th>
            </tr>
          </thead>
          <tbody id="trials-tbody"></tbody>
        </table>
      </div>
    </div>

    <!-- 4. Risk Sentinel Gate 2 Audit & 5-Gate Strategy Promotion Pipeline -->
    <div class="grid-2">
      <div class="card">
        <div class="card-head">
          <div>
            <h3 class="card-title" id="audit-card-title">Risk Sentinel — Gate 2 Red-Team Audit</h3>
            <div class="card-subtitle" id="audit-summary">Select a trial above to inspect its 6 quantitative checks.</div>
          </div>
          <button class="help-btn" onclick="openHelp('risk_audit')">? Help</button>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Quantitative Check</th>
                <th><span class="term" data-term="audit_verdict">Verdict</span></th>
                <th>Measured</th>
                <th>Required Bar</th>
                <th>Plain-English Assessment</th>
              </tr>
            </thead>
            <tbody id="audit-tbody"></tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-head">
          <div>
            <h3 class="card-title">5-Gate Strategy Promotion Pipeline (MF-RFC-0002)</h3>
            <div class="card-subtitle">
              Sequential capital safety locks from <span class="term" data-term="gate_0">Gate 0</span> hypothesis to <span class="term" data-term="gate_3">Gate 3</span> multi-week soak and <span class="term" data-term="gate_4">Gate 4</span> live trading.
            </div>
          </div>
          <button class="help-btn" onclick="openHelp('gate_pipeline')">? Help</button>
        </div>
        <div id="gate-cards"></div>
      </div>
    </div>

    <!-- 5. Gate 3 Automatic Paper-Soak Telemetry & Implementation Shortfall Blotter -->
    <div class="grid-2">
      <div class="card">
        <div class="card-head">
          <div>
            <h3 class="card-title">Gate 3 Auto-Soak Portfolio Snapshots</h3>
            <div class="card-subtitle">
              Updated automatically on every background tick — tracks mark-to-market equity, <span class="term" data-term="garch_vol">GARCH Vol</span>, and <span class="term" data-term="es_95">ES_95</span>.
            </div>
          </div>
          <button class="help-btn" onclick="openHelp('soak_nav')">? Help</button>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th id="nav-ts-header">Timestamp (Local)</th>
                <th>Strategy</th>
                <th><span class="term" data-term="paper_live">Mode</span></th>
                <th>Equity</th>
                <th><span class="term" data-term="gross_exposure">Gross Exp</span></th>
                <th><span class="term" data-term="garch_vol">GARCH Vol</span></th>
                <th><span class="term" data-term="es_95">ES_95 ($)</span></th>
              </tr>
            </thead>
            <tbody id="nav-tbody"></tbody>
          </table>
        </div>
      </div>

      <div class="card">
        <div class="card-head">
          <div>
            <h3 class="card-title">Order &amp; <span class="term" data-term="shortfall">Implementation Shortfall</span> Blotter</h3>
            <div class="card-subtitle">
              Every simulated/paper fill priced against live <span class="term" data-term="spread_bps">Spread (bps)</span> and <span class="term" data-term="sqrt_impact">Square-Root Impact</span>.
            </div>
          </div>
          <button class="help-btn" onclick="openHelp('shortfall_blotter')">? Help</button>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Time</th>
                <th>Ticker</th>
                <th>Side</th>
                <th>Shares</th>
                <th><span class="term" data-term="mid_price">Mid</span></th>
                <th>Fill</th>
                <th><span class="term" data-term="spread_bps">Spread</span></th>
                <th><span class="term" data-term="sqrt_impact">Impact</span></th>
                <th><span class="term" data-term="shortfall">Shortfall</span></th>
              </tr>
            </thead>
            <tbody id="fills-tbody"></tbody>
          </table>
        </div>
      </div>
    </div>

  </section>

  <!-- ========================================================= TAB 2: FUND DECISION LOG (SLACK-STYLE THREAD) -->
  <section id="tab-log" class="tab">
    <div class="slack-shell">
      <div class="slack-header">
        <div>
          <h3 class="slack-channel-title">
            <span class="slack-hash">#</span>
            <span>fund-desk-decisions</span>
            <span class="pill info" style="font-size:11px;"><span id="log-header-count">0</span> messages</span>
          </h3>
          <div class="slack-topic">
            Live multi-agent decision thread — circular persona avatars, critical metrics on the one-liner, causal reasoning in each bubble.
          </div>
        </div>
        <div class="slack-header-actions">
          <div class="avatar-stack" id="log-avatar-stack" title="Filter thread by agent persona"></div>
          <button class="ctrl-btn active" id="log-order-btn" onclick="toggleLogOrder()">
            Order: Chronological (#1 &rarr; Latest)
          </button>
          <button class="help-btn" onclick="openHelp('fund_log')">? Help</button>
        </div>
      </div>

      <div class="slack-filter-bar">
        <div class="log-filters" id="log-agent-filters"></div>
      </div>

      <div class="chat-thread" id="decision-stream"></div>
    </div>
  </section>

  <!-- ========================================================= TAB 3: QUANT ACADEMY & DESK SOULS -->
  <section id="tab-academy" class="tab">

    <div class="card">
      <div class="card-head">
        <div>
          <h3 class="card-title" id="edu-header">Quant Educator — Worked Arithmetic on Selected Trial</h3>
          <div class="card-subtitle">Step-by-step numbers from your selected trial plugged directly into our <code>qtmath</code> formulas.</div>
        </div>
        <button class="help-btn" onclick="openHelp('educator_box')">? Help</button>
      </div>
      <div id="edu-cards"></div>
    </div>

    <div class="card">
      <div class="card-head">
        <div>
          <h3 class="card-title">Interactive Quantitative Trading Glossary</h3>
          <div class="card-subtitle">Plain-English dictionary of every quantitative, statistical, and execution term in the Cockpit.</div>
        </div>
        <button class="help-btn" onclick="openHelp('glossary_box')">? Help</button>
      </div>
      <input type="text" id="glossary-filter" class="glossary-search" placeholder="Search any term (e.g., Sharpe, Cointegration, Kelly, Shortfall, ES_95)..." oninput="renderGlossary()" />
      <div class="glossary-grid" id="glossary-grid"></div>
    </div>

    <div class="card">
      <div class="card-head">
        <div>
          <h3 class="card-title">Micro-Fund Desk Roster &amp; SOUL Governance (MF-RFC-0002 / MF-RFC-0003)</h3>
          <div class="card-subtitle">Separation of duties across our 7 AI agent seats — signal creators never grade their own risk.</div>
        </div>
        <button class="help-btn" onclick="openHelp('souls_box')">? Help</button>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Seat / SOUL</th><th>Active Provider</th><th>Assigned Model</th><th>Effort</th><th>Mandate &amp; Veto / Sign-Off Authority</th></tr></thead>
          <tbody id="souls-tbody"></tbody>
        </table>
      </div>
    </div>

  </section>

  <!-- ========================================================= TAB 4: AUTOMATION & AI SETUP -->
  <section id="tab-setup" class="tab">

    <!-- 1. Automation Master Switch & Subsystem Cadence -->
    <div class="card">
      <div class="card-head">
        <div>
          <h3 class="card-title">Autonomous Desk Controls &amp; Cadence</h3>
          <div class="card-subtitle">
            Turn the background <span class="term" data-term="auto_tick">Paper-Soak Daemon</span> and <span class="term" data-term="ai_orchestrator">AI Agent Orchestrator</span> ON or OFF live without touching live-capital locks.
          </div>
        </div>
        <button class="help-btn" onclick="openHelp('automation_controls')">? Help</button>
      </div>

      <div class="setup-banner" id="master-auto-banner">
        <div>
          <div style="font-size:15px; font-weight:700; color:var(--text);">Master Automation Switch</div>
          <div class="card-subtitle" id="master-auto-desc">
            Governs both the deterministic paper-soak tick daemon and scheduled AI research/retro runs.
          </div>
        </div>
        <label class="toggle-switch">
          <input type="checkbox" id="cfg-master-enabled" onchange="onAutomationControlChange()" />
          <span class="toggle-track"></span>
          <span class="toggle-label" id="cfg-master-label">ON</span>
        </label>
      </div>

      <div class="grid-2">
        <div class="sub-panel">
          <div class="sub-panel-head">
            <div>
              <strong>Plane 1 · Paper-Soak Runtime Daemon</strong>
              <div class="card-subtitle">Zero-LLM deterministic mark-to-market, risk circuit breakers, and simulated fills.</div>
            </div>
            <label class="toggle-switch">
              <input type="checkbox" id="cfg-soak-enabled" onchange="onAutomationControlChange()" />
              <span class="toggle-track"></span>
              <span class="toggle-label" id="cfg-soak-label">ON</span>
            </label>
          </div>
          <div class="field-row">
            <div class="field-group">
              <label for="cfg-tick-seconds">Auto-Tick Interval (Seconds)</label>
              <input type="number" id="cfg-tick-seconds" class="ui-input mono" min="10" max="86400" value="60" oninput="markSettingsDirty()" />
            </div>
            <div class="field-group">
              <label>Live Daemon Status</label>
              <div id="cfg-soak-runtime-status" class="pill info" style="justify-content:center; padding:8px 12px;">CHECKING...</div>
            </div>
          </div>
        </div>

        <div class="sub-panel">
          <div class="sub-panel-head">
            <div>
              <strong>Plane 2 · Autonomous AI Desk Orchestrator</strong>
              <div class="card-subtitle">Scheduled <code>cio-orchestrator</code> R&amp;D sprints and weekly Friday retrospectives.</div>
            </div>
            <label class="toggle-switch">
              <input type="checkbox" id="cfg-ai-enabled" onchange="onAutomationControlChange()" />
              <span class="toggle-track"></span>
              <span class="toggle-label" id="cfg-ai-label">OFF</span>
            </label>
          </div>
          <div class="field-row">
            <div class="field-group">
              <label for="cfg-ai-cadence">R&amp;D Sprint Cadence</label>
              <select id="cfg-ai-cadence" class="ui-select" onchange="onAutomationControlChange()">
                <option value="weekly">Weekly · Fridays 16:30 ET (Recommended)</option>
                <option value="daily">Daily Post-Close · Mon–Fri 16:15 ET</option>
                <option value="manual">Manual Only (On-Demand)</option>
              </select>
            </div>
            <div class="field-group">
              <label for="cfg-max-trials"><span class="term" data-term="trials_n">Max Trials / Sprint</span></label>
              <input type="number" id="cfg-max-trials" class="ui-input mono" min="1" max="10" value="3" oninput="markSettingsDirty()" />
            </div>
          </div>
          <div class="field-group">
            <label>Next Scheduled Run (Local Time)</label>
            <div id="cfg-ai-next-run" class="pill warn" style="justify-content:center; padding:8px 12px;">CHECKING...</div>
          </div>
          <label style="display:flex; align-items:center; gap:8px; font-size:13px; color:var(--text-sec); cursor:pointer;">
            <input type="checkbox" id="cfg-weekly-retro" onchange="markSettingsDirty()" />
            <span>Auto-generate Weekly Friday Retrospective RFC (<code>docs/retros/</code>)</span>
          </label>
          <div style="display:flex; align-items:center; justify-content:space-between; gap:10px; flex-wrap:wrap; padding-top:8px; border-top:1px solid var(--border);">
            <div id="cfg-ai-last-run" style="font-family:var(--mono); font-size:11.5px; color:var(--muted);">No sprints run yet in this session</div>
            <button id="btn-run-sprint-now" class="ctrl-btn active" onclick="runSprintNow()">Run Sprint Now</button>
          </div>
        </div>
      </div>

      <div style="display:flex; align-items:center; justify-content:space-between; gap:12px; margin-top:18px; flex-wrap:wrap;">
        <div class="save-status" id="auto-save-status"></div>
        <button class="primary-btn" onclick="saveAutomationSettings()">Save &amp; Apply Automation Settings</button>
      </div>
    </div>

    <!-- 2. Local CLI Runtimes & Direct Cloud AI API Connections -->
    <div class="card">
      <div class="card-head">
        <div>
          <h3 class="card-title">AI Model Providers — Local CLIs &amp; Direct Cloud APIs</h3>
          <div class="card-subtitle">
            Connect local CLI subscriptions (<strong>Local Antigravity</strong>, <strong>Claude Code CLI</strong>) or direct API keys (<strong>Gemini</strong>, <strong>Anthropic Claude</strong>, <strong>OpenAI</strong>). Keys save strictly to git-ignored <code>.env</code>.
          </div>
        </div>
        <button class="help-btn" onclick="openHelp('ai_providers')">? Help</button>
      </div>

      <div style="font-size:12px; font-weight:700; text-transform:uppercase; letter-spacing:0.6px; color:var(--accent); margin-bottom:10px;">
        Local CLI Runtimes (Uses Your Signed-In Local Tooling)
      </div>
      <div class="provider-grid" id="local-cli-grid" style="margin-bottom:22px;"></div>

      <div style="font-size:12px; font-weight:700; text-transform:uppercase; letter-spacing:0.6px; color:var(--purple); margin-bottom:10px;">
        Direct Cloud AI API Connections (Stored in Git-Ignored .env Only)
      </div>
      <div class="provider-grid" id="cloud-api-grid"></div>
    </div>

    <!-- 3. Per-Agent Model & Reasoning Effort Definitions -->
    <div class="card">
      <div class="card-head">
        <div>
          <h3 class="card-title">Per-Agent Model &amp; Reasoning Effort Definitions (All 7 SOULs)</h3>
          <div class="card-subtitle">
            Assign any provider, model, and effort level per desk seat — or apply a curated 1-click preset across all 7 positions.
          </div>
        </div>
        <button class="help-btn" onclick="openHelp('agent_routing')">? Help</button>
      </div>

      <div class="preset-bar">
        <span style="font-size:12px; color:var(--muted); font-weight:600; margin-right:4px;">1-Click Desk Presets:</span>
        <button class="ctrl-btn" onclick="applyAgentPreset('antigravity_cli')">Local Antigravity (Gemini 4)</button>
        <button class="ctrl-btn" onclick="applyAgentPreset('gemini_api')">Google Gemini API</button>
        <button class="ctrl-btn" onclick="applyAgentPreset('claude_code_cli')">Claude Code CLI</button>
        <button class="ctrl-btn" onclick="applyAgentPreset('claude_api')">Anthropic Claude API</button>
        <button class="ctrl-btn" onclick="applyAgentPreset('openai_api')">OpenAI (GPT-5.4 / o3)</button>
      </div>

      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Desk Seat / SOUL</th>
              <th>Provider</th>
              <th>Model ID (Curated or Custom)</th>
              <th>Reasoning Effort</th>
            </tr>
          </thead>
          <tbody id="agent-routing-tbody"></tbody>
        </table>
      </div>

      <div style="display:flex; align-items:center; justify-content:space-between; gap:12px; margin-top:18px; flex-wrap:wrap;">
        <div class="save-status" id="agent-save-status"></div>
        <button class="primary-btn" onclick="saveAgentRouting()">Save Per-Agent Model Definitions</button>
      </div>
    </div>

  </section>
</main>

<!-- Floating Technical Tooltip -->
<div id="term-tooltip"></div>

<!-- Per-Screen & Per-Box Help Modal -->
<div id="help-modal" class="modal-backdrop" onclick="if(event.target===this)closeHelp()">
  <div class="modal-box" role="dialog" aria-modal="true">
    <div class="modal-head">
      <h2 id="help-modal-title">Help</h2>
      <button class="help-btn" onclick="closeHelp()">Close &times;</button>
    </div>
    <div id="help-modal-body"></div>
  </div>
</div>

<script>
/* =========================================================================
   1. COMPREHENSIVE TECHNICAL GLOSSARY (Powers Every Tooltip + Glossary Grid)
   ========================================================================= */
const GLOSSARY = {
  execution_mode: {
    title: "Execution Mode Lock (PAPER vs. LIVE)",
    rfc: "MF-RFC-0200 §7",
    body: "Hardware-style safety lock controlling whether the platform can route real-money orders. Locked to PAPER during research and multi-week simulation so zero real dollars can be risked accidentally.",
    guide: "Safe default: EXECUTION: PAPER"
  },
  alpaca_feed: {
    title: "Alpaca Market Data & Paper Broker Status",
    rfc: "MF-RFC-0201 §4",
    body: "Shows whether your Alpaca Paper API keys in .env are connected. 'ALPACA PAPER: READY' means we can sync real US stock/ETF bars (IEX feed) and run paper execution.",
    guide: "Green = Real Alpaca connection active"
  },
  trials_n: {
    title: "Cumulative Trial Count (N)",
    rfc: "MF-RFC-0101 §3.4",
    body: "The total number of backtests ever run in this fund, locked inside an append-only SQLite table that blocks deletion. Testing 20 random ideas gives a 64% chance of finding a fake winner by luck—tracking N lets us adjust our skepticism automatically.",
    guide: "Formula: P(>=1 fake win) = 1 - (1 - 0.05)^N"
  },
  auto_tick: {
    title: "Automatic Background Paper-Soak Heartbeat",
    rfc: "MF-RFC-0203 §5",
    body: "Instead of clicking buttons manually, the Cockpit server automatically runs a Gate 3 paper-simulation tick every N seconds in the background—marking positions to market, checking risk circuit breakers, and logging simulated fills.",
    guide: "Configurable via FUND_AUTO_TICK_SECONDS in .env"
  },
  sharpe: {
    title: "Annualized Sharpe Ratio (SR)",
    rfc: "MF-RFC-0103 §4.2",
    body: "Excess return earned above the 3% risk-free rate per unit of volatility (annualized by multiplying daily Sharpe by sqrt(252) = 15.87). Measures how smooth a return stream is, though it must always be paired with tail-loss metrics (ES_95 & MaxDD).",
    guide: "< 0.5 Weak · 0.8-1.5 Solid · > 2.5 Suspect look-ahead bug!"
  },
  t_stat: {
    title: "t-Statistic of a Sharpe Ratio",
    rfc: "MF-RFC-0101 §3.2",
    body: "Signal-to-noise proof that a positive Sharpe ratio came from real edge rather than a short lucky streak. Computed as Annual Sharpe * sqrt(Years). A Sharpe of 1.0 needs 4 full years of out-of-sample data just to reach t = 2.0!",
    guide: "Gate 2 Passing Bar: t-Stat >= 2.00 (~95% confidence)"
  },
  sr0: {
    title: "Expected Maximum Luck Sharpe (SR0)",
    rfc: "MF-RFC-0101 §4.3",
    body: "If you tested N completely worthless coin-flip strategies, how high a Sharpe would the single luckiest one display purely by chance? As N grows (e.g., 50 tries -> SR0 ~ 1.14), your bot must clear a higher bar to prove it isn't just data-snooping luck.",
    guide: "Your strategy's Sharpe MUST beat SR0"
  },
  deflated_sharpe: {
    title: "Deflated Sharpe Ratio (DSR)",
    rfc: "MF-RFC-0101 §4.3",
    body: "The probability (%) that your strategy has genuine positive skill AFTER penalizing for total trials N, short sample length, negative return skewness, and fat-tailed crash kurtosis.",
    guide: "Gate 2 Passing Bar: DSR >= 65%"
  },
  cagr: {
    title: "Compound Annual Growth Rate (CAGR)",
    rfc: "MF-RFC-0102 §3.2",
    body: "True geometric annual rate at which $100,000 compounded over the out-of-sample period, after volatility drag (mean - sigma^2/2) and transaction costs.",
    guide: "Compounded wealth growth per year"
  },
  vol_drag: {
    title: "Volatility Drag (sigma^2 / 2)",
    rfc: "MF-RFC-0103 §3.2",
    body: "Because +50% followed by -50% leaves you down -25% (not 0%), return variance eats away at compounded growth at a rate of half the variance (sigma^2 / 2). Lowering volatility directly boosts long-run wealth.",
    guide: "Compounded growth ~ Arithmetic Mean - 0.5 * Vol^2"
  },
  ff_alpha: {
    title: "Fama-French Orthogonal Net Alpha",
    rfc: "MF-RFC-0103 §4.1",
    body: "Annualized return left over AFTER regressing out plain stock-market exposure (MKT), small-cap tilt (SMB), and value-stock tilt (HML). Tells you whether the bot creates true independent profit instead of just mimicking passive ETFs while charging turnover costs.",
    guide: "Gate 2 Passing Bar: Alpha > +0.50%/yr"
  },
  beta_mkt: {
    title: "Market Beta (beta_MKT)",
    rfc: "MF-RFC-0103 §4.1",
    body: "How sensitively the bot moves with the S&P 500 (SPY). Beta = 1.00 moves 1:1 with the stock market; Beta = 0.00 is market-neutral (uncorrelated with stock crashes).",
    guide: "Pairs bots require |Beta| <= 0.20 · Rotation bots <= 0.85"
  },
  max_drawdown: {
    title: "Maximum Drawdown (MaxDD)",
    rfc: "MF-RFC-0103 §4.4",
    body: "Worst historical peak-to-trough percentage drop in portfolio equity before recovering a new high. Captures the worst real-time psychological and capital pain an investor would have endured.",
    guide: "Micro-Fund Bot Budget: MaxDD <= 12.00%"
  },
  circuit_breaker: {
    title: "Automated Risk Circuit Breaker",
    rfc: "MF-RFC-0002 §5.4",
    body: "Hard safety fuse inside RiskSentinel middleware. Automatically halts new entries and flattens positions to 100% cash if strategy drawdown reaches 12% or a single-day crash breaches the Expected Shortfall (ES_95) multiple.",
    guide: "Protects against runaway tail blow-ups"
  },
  var_95: {
    title: "Daily 95% Value at Risk (VaR_95)",
    rfc: "MF-RFC-0103 §4.4",
    body: "Dollar loss threshold at the edge of the worst 5% of trading days (1.645 * daily_vol * Equity). On 19 out of 20 trading days, loss should stay smaller than VaR_95—but VaR alone doesn't say how bad that 20th day gets (see ES_95).",
    guide: "Formula: VaR_95 = 1.645 * sigma_day * Equity"
  },
  es_95: {
    title: "Daily 95% Expected Shortfall (ES_95)",
    rfc: "MF-RFC-0103 §4.4",
    body: "Average dollar loss GIVEN that you are experiencing one of the worst 5% tail days. Superior to VaR because it measures how severe bad crash days actually get.",
    guide: "Always larger and more honest than VaR_95"
  },
  garch_vol: {
    title: "GARCH(1,1) Forecast Volatility",
    rfc: "MF-RFC-0102 §2.5",
    body: "Market calm clusters with calm, and storms cluster with storms. GARCH updates tomorrow's expected volatility from today's shock so RiskSentinel automatically shrinks bet sizes during turbulent weeks.",
    guide: "sigma_t^2 = omega + alpha * shock^2 + beta * sigma_{t-1}^2"
  },
  kelly_cap: {
    title: "Fractional Kelly Position Ceiling",
    rfc: "MF-RFC-0103 §4.3",
    body: "Kelly computes the theoretical bet size maximizing long-run log growth, but full Kelly experiences brutal swings if your edge estimate is slightly noisy. Our charter locks bots to at most Half-Kelly (0.5x) in research and Quarter-Kelly (0.25x) in soak/live.",
    guide: "Half-Kelly keeps ~75% of growth with ~75% less variance"
  },
  walk_forward: {
    title: "Purged Walk-Forward Validation",
    rfc: "MF-RFC-0101 §4.2",
    body: "Trains parameters strictly on a block of past dates, purges overlapping boundary bars so future information cannot leak, tests on the unseen next block, and rolls forward through history. Every equity curve shown here is 100% Out-of-Sample.",
    guide: "Signal at bar t ALWAYS executes no earlier than bar t + 1"
  },
  net_equity: {
    title: "Net Portfolio Equity (After Friction)",
    rfc: "MF-RFC-0104 §2",
    body: "What your account actually keeps after paying bid-ask spreads and square-root market impact on every single rebalance.",
    guide: "Solid cyan curve on the Equity Graph"
  },
  gross_equity: {
    title: "Gross Theoretical Equity (Before Friction)",
    rfc: "MF-RFC-0104 §2.4",
    body: "What a frictionless textbook paper model would have earned at mid-prices with zero spread or slippage. The gap between Gross and Net visualizes exact execution cost leakage.",
    guide: "Dashed slate curve on the Equity Graph"
  },
  spy_benchmark: {
    title: "SPY Buy-and-Hold Benchmark",
    rfc: "MF-RFC-0103 §4.1",
    body: "What passively holding $100,000 in the S&P 500 ETF (SPY) over the exact same out-of-sample dates produced. Helps you compare return AND crash smoothness visually.",
    guide: "Violet curve (click legend item to show/hide)"
  },
  mid_price: {
    title: "Mid Price",
    rfc: "MF-RFC-0104 §2.1",
    body: "Halfway price between the highest buyer quote (Bid) and lowest seller quote (Ask): (Bid + Ask) / 2. Represents instantaneous fair value before paying the spread to trade.",
    guide: "Buying pays above Mid (Ask); selling receives below Mid (Bid)"
  },
  spread_bps: {
    title: "Quoted Bid-Ask Spread (bps)",
    rfc: "MF-RFC-0104 §2.1",
    body: "Cost of immediacy charged by market makers, measured in basis points (1 bp = 0.01% of price). Crossing a 4 bps spread loses 2 bps entering and 2 bps exiting.",
    guide: "ExecutionRouter pauses entries if Spread > 25 bps"
  },
  sqrt_impact: {
    title: "Square-Root Market Impact (bps)",
    rfc: "MF-RFC-0104 §2.3",
    body: "How much your own order pushes the market price against you: Y * daily_vol * sqrt(Order_Shares / Daily_Volume). Small personal micro-fund orders enjoy tiny impact in liquid ETFs!",
    guide: "dP/P = Y * sigma * sqrt(Q / V)"
  },
  shortfall: {
    title: "Implementation Shortfall ($)",
    rfc: "MF-RFC-0104 §2.4",
    body: "Total dollar slippage between theoretical paper value at the decision-time Mid Price and the actual dollars paid/received on fills. If friction eats >55% of gross gains, RiskSentinel vetoes the bot.",
    guide: "Shortfall = Paper P&L - Realized Fill P&L"
  },
  gross_exposure: {
    title: "Gross Portfolio Exposure",
    rfc: "MF-RFC-0103 §2",
    body: "Sum of absolute position weights (|Longs| + |Shorts|). For example, +40% Long XLK and -40% Short QQQ has 80% Gross Exposure and 0% Net Exposure.",
    guide: "Capped at <= 100% (1.0x unlevered ceiling)"
  },
  timeframe: {
    title: "Bar Timeframe (1d, 1h, 15m)",
    rfc: "MF-RFC-0201 §2.1",
    body: "Candle interval on which signals evaluate after bar completion: 1d (252 bars/yr, lowest spread drag), 1h (1,638 regular US session bars/yr), or 15m (6,552 bars/yr).",
    guide: "Start on 1d bars to minimize transaction leakage"
  },
  data_source: {
    title: "Market Data Provenance (alpaca_iex vs. synthetic_fixture)",
    rfc: "MF-RFC-0201 §5",
    body: "Identifies where price bars came from. 'alpaca_iex' is real historical US exchange data from Alpaca; 'synthetic_fixture' is an offline lab test generator that RiskSentinel automatically blocks from promoting any bot to Gate 2+.",
    guide: "Only real market data (alpaca_iex / sip) can pass Gate 2"
  },
  paper_live: {
    title: "Gate 3 Simulation Mode (paper_live vs. alpaca_paper)",
    rfc: "MF-RFC-0202 §5",
    body: "'paper_live' simulates bid-ask + impact fills locally in SQLite against synced market quotes; 'alpaca_paper' routes orders directly to your risk-free Alpaca Paper brokerage sandbox.",
    guide: "Minimum 3-4 weeks of clean real-data soak required before Gate 4"
  },
  audit_verdict: {
    title: "Risk Sentinel Gate 2 Verdict (PASS vs. VETO)",
    rfc: "MF-RFC-0002 §3.1",
    body: "Independent Red-Team decision. RiskSentinel holds unilateral VETO power: if ANY of the 6 statistical, alpha, drawdown, friction, or real-data checks fails, the bot is blocked from capital promotion.",
    guide: "All 6 checks must be PASS to reach Gate 2"
  },
  cointegration: {
    title: "Cointegration, ADF Test & Half-Life",
    rfc: "MF-RFC-0102 §2.3-2.4",
    body: "Two assets can have 95% daily correlation (like XLK and QQQ) yet still drift permanently apart! Cointegration means their price spread is tethered by an economic rubber band (verified by ADF t-stat < -2.57) that snaps halfway shut every 'Half-Life' days.",
    guide: "Never trade pairs mean reversion without passing the ADF test"
  },
  hmm_regime: {
    title: "Filtered Hidden Markov Model (HMM) Regime",
    rfc: "MF-RFC-0101 §4.5",
    body: "Infers the probability that the market is currently in a Calm/Trending state vs. a Stressed/High-Volatility state using strictly past returns (forward Bayesian filter—zero future look-ahead).",
    guide: "Used to step aside or shift defensive during market storms"
  },
  gate_0: {
    title: "Gate 0 — Hypothesis RFC",
    rfc: "MF-RFC-0002 §4",
    body: "Written specification in docs/strategies/ explaining who is on the other side of the trade, the exact math, and what evidence would falsify the idea—before writing backtest code.",
    guide: "Stage 1 of 5 before live money"
  },
  gate_1: {
    title: "Gate 1 — Purged Walk-Forward Backtest",
    rfc: "MF-RFC-0002 §4",
    body: "Historical out-of-sample test enforcing lag >= 1 execution, realistic bid-ask + square-root impact costs, and permanent logging into Trial Counter N.",
    guide: "Stage 2 of 5 before live money"
  },
  gate_2: {
    title: "Gate 2 — Risk Sentinel Red-Team Audit",
    rfc: "MF-RFC-0002 §4",
    body: "Independent verification clearing t-Stat >= 2.0, Deflated Sharpe >= 65%, positive Fama-French orthogonal alpha, MaxDD <= 12%, friction survival, and real Alpaca market data.",
    guide: "Stage 3 of 5 before live money"
  },
  gate_3: {
    title: "Gate 3 — Multi-Week Real-Data Paper Soak",
    rfc: "MF-RFC-0002 §4",
    body: "3 to 4+ weeks of continuous automatic forward paper trading on live market quotes with zero mid-run code tweaks, verifying that real fills match modeled Implementation Shortfall.",
    guide: "Stage 4 of 5 before live money"
  },
  gate_4: {
    title: "Gate 4 — Principal Comprehension & Graduated Live Capital",
    rfc: "MF-RFC-0002 §4",
    body: "Requires Quant Educator comprehension co-sign ('Zero Black Boxes') plus your explicit manual key/env unlock, starting with a small pilot allocation and armed circuit breakers.",
    guide: "Final stage — strictly locked by Human Principal"
  },
  seat_cio: {
    title: "CIO & Chief of Staff (cio-orchestrator)",
    rfc: "souls/cio-orchestrator.md",
    body: "Chairs the Investment Committee (Gemini 4 Carbon · High). Commissions research trials, enforces Doc-First governance, and holds or advances strategies across Gates 0-4.",
    guide: "Cannot override a Risk Sentinel VETO or unlock live capital"
  },
  seat_alpha: {
    title: "Quantitative Alpha Researcher (alpha-researcher)",
    rfc: "souls/alpha-researcher.md",
    body: "Empirical time-series researcher (Gemini 4 Carbon · High). Formulates hypotheses, fits purged walk-forward folds, and logs 100% of trials N. Proposes; never self-approves.",
    guide: "Enforces strict lag >= 1 causal execution"
  },
  seat_risk: {
    title: "Chief Risk & Validation Officer (risk-sentinel)",
    rfc: "souls/risk-sentinel.md",
    body: "Independent Red-Team auditor (Gemini 4 Carbon · High) with unilateral Gate 2/3 VETO authority. Enforces t-Stat >= 2.0, Deflated Sharpe, Fama-French alpha, Half/Quarter-Kelly caps, and drawdown/ES_95 circuit breakers.",
    guide: "Holds unilateral VETO power over capital promotion"
  },
  seat_sys: {
    title: "Platform & Data Systems Architect (systems-architect)",
    rfc: "souls/systems-architect.md",
    body: "Quantitative software & data engineer (Gemini 4 Neon · High). Maintains point-in-time market stores, bar-completion UTC bounds, append-only SQLite audit triggers, and Cockpit infrastructure.",
    guide: "Guarantees backtest-to-live single-codepath parity"
  },
  seat_exec: {
    title: "Execution & Microstructure Specialist (execution-trader)",
    rfc: "souls/execution-trader.md",
    body: "Order routing & transaction cost lead (Gemini 4 Neon · Medium/High). Enforces 25 bps spread guards, rebalance deadbands to stop churn, parent-order square-root impact, and Implementation Shortfall tracking.",
    guide: "Stops theoretical alpha from leaking to bid-ask spreads"
  },
  seat_perf: {
    title: "Performance Analyst & Retro Auditor (performance-analyst)",
    rfc: "souls/performance-analyst.md",
    body: "Portfolio scorekeeper (Gemini 4 Hydrogen · Medium). Marks persisted paper-soak share holdings to market, monitors shortfall drift against walk-forward expectations, and drafts retrospective RFCs.",
    guide: "Maintains institutional audit memory"
  },
  seat_edu: {
    title: "Quant Educator & Principal Tutor (quant-educator)",
    rfc: "souls/quant-educator.md",
    body: "Dedicated pedagogical partner. Translates every trial's statistics, factor alpha, and risk bounds into plain-English worked arithmetic and co-signs Gate 4 Principal Comprehension.",
    guide: "Enforces the Charter's Zero Black Boxes rule"
  },
  ai_orchestrator: {
    title: "Autonomous AI Desk Orchestrator (Plane 2)",
    rfc: "MF-RFC-0203 §3",
    body: "Controls scheduled multi-agent R&D sprints (cio-orchestrator -> alpha-researcher -> risk-sentinel) and weekly Friday retrospectives. Separate from Plane 1's deterministic 60s paper-soak loop.",
    guide: "Capped by Max Trials / Sprint to protect Deflated Sharpe"
  }
};

// Phrases automatically wrapped with dotted tooltips inside dynamic prose/tables
const AUTO_TERM_PATTERNS = [
  [/\bSharpe t-Statistic\b/g, "t_stat"],
  [/\bsharpe_t_stat\b/g, "t_stat"],
  [/\bt-stat\b/gi, "t_stat"],
  [/\bDeflated Sharpe\b/g, "deflated_sharpe"],
  [/\bDSR\b/g, "deflated_sharpe"],
  [/\bSR0\b/g, "sr0"],
  [/\bFama-French\b/g, "ff_alpha"],
  [/\bbeta_MKT\b/g, "beta_mkt"],
  [/\bMax Drawdown\b/g, "max_drawdown"],
  [/\bImplementation Shortfall\b/gi, "shortfall"],
  [/\bsquare-root market impact\b/gi, "sqrt_impact"],
  [/\bbid-ask spread\b/gi, "spread_bps"],
  [/\bsynthetic_fixture\b/g, "data_source"],
  [/\balpaca_iex\b/g, "data_source"],
  [/\bHalf-Kelly\b/g, "kelly_cap"],
  [/\bES_95\b/g, "es_95"],
  [/\bVaR_95\b/g, "var_95"],
  [/\bHMM\b/g, "hmm_regime"],
  [/\bADF\b/g, "cointegration"],
  [/\bhalf-life\b/gi, "cointegration"]
];

function enrichTextWithTooltips(rawText) {
  let safe = String(rawText || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/`([^`]+)`/g, "<code>$1</code>");
  for (const [regex, key] of AUTO_TERM_PATTERNS) {
    safe = safe.replace(regex, match => `<span class="term" data-term="${key}">${match}</span>`);
  }
  return safe;
}

/* =========================================================================
   2. PER-SCREEN & PER-BOX HELP MODALS (`?`)
   ========================================================================= */
const HELP_TOPICS = {
  screen_guide: {
    title: "Welcome to Your Quant Micro-Fund Cockpit",
    what: "This Cockpit is your single pane of glass for researching, auditing, paper-soaking, and understanding quantitative trading bots before any real money is ever put at risk.",
    how: [
      "Hover any dotted term anywhere in the Cockpit for an instant plain-English definition, and click '?' on any box for a clear walkthrough.",
      "Desk: Click any row in the Research Trial Ledger and the top KPIs, both interactive graphs, and the Risk Sentinel audit update immediately in place.",
      "Chat: Follow every multi-agent decision in chronological order inside the Slack-style #fund-desk-decisions thread.",
      "Learn & Setup: Inspect step-by-step worked math on your selected trial in Learn, or toggle automation and configure local CLIs / AI model APIs in Setup."
    ],
    why: "Combining strict statistical filters with complete transparency ensures we never deploy a 'black-box' bot you don't understand or a lucky backtest that fails in live trading."
  },
  kpi_strip: {
    title: "Selected Trial & Live Soak KPI Strip",
    what: "Summarizes the four core questions for whichever Research Trial you currently have selected, alongside your live automatic Gate 3 Paper-Soak equity.",
    how: [
      "Card 1 (Sharpe & Proof): Look for Sharpe > Luck SR0, t-Stat >= 2.00, and Deflated Sharpe (DSR) >= 65%. If below, the result could easily be random noise.",
      "Card 2 (Orthogonal Alpha): Shows annualized return AFTER subtracting plain stock-market movement (Beta). Positive FF Alpha means the bot adds true new value to your portfolio.",
      "Card 3 (Tail Risk): Shows historical Max Drawdown (budget <= 12%) plus how many dollars a bad 5% tail day is expected to lose (ES_95).",
      "Card 4 (Live Auto-Soak): Shows the forward paper portfolio ticking automatically in the background."
    ],
    why: "Prevents getting seduced by raw return % without checking whether it was just lucky noise, leveraged market beta, or exposed to deep crash risk."
  },
  equity_chart: {
    title: "Interactive Out-of-Sample Equity & Friction Graph",
    what: "Plots how $100,000 evolved strictly on unseen Out-of-Sample walk-forward dates—comparing Net Equity (cyan), Gross Pre-Friction Equity (dashed slate), and passive SPY Buy & Hold (violet).",
    how: [
      "Hover anywhere to inspect the exact date, dollar values, % return, and cumulative dollars lost to bid-ask spread & market impact.",
      "Use your mouse scroll wheel (or + / - / Reset buttons) to zoom into specific market regimes like the 2022 bear market, and click-drag left or right to pan.",
      "Click any item in the legend above the chart to toggle Net, Gross, or SPY on and off."
    ],
    why: "Many trading ideas look great on Gross mid-prices (dashed line) and bleed out once real spreads are deducted (cyan line). Seeing both together—plus SPY—exposes execution drag immediately."
  },
  drawdown_chart: {
    title: "Interactive Underwater Drawdown & Circuit-Breaker Graph",
    what: "Shows how far below its highest historical peak the bot sat on every single day (0% = at an all-time high; -8% = down 8% from peak), relative to our -12.00% automated kill-switch line.",
    how: [
      "Zooming, panning, and hovering are 100% synchronized with the Equity Graph next to it.",
      "If the red drawdown curve touches the amber -12.00% line (or if a single-day crash breaches the ES_95 tail threshold), RiskSentinel halts the bot to cash—appearing as a flat horizontal line afterward."
    ],
    why: "In compounding, avoiding deep holes matters as much as finding gains: a -10% dip needs +11.1% to recover, while a -50% crash demands +100% just to break even."
  },
  trial_ledger: {
    title: "Append-Only Research Trial Ledger (1..N)",
    what: "Permanent laboratory notebook recording every walk-forward backtest ever run. Protected by database triggers so failed trials can never be deleted or hidden.",
    how: [
      "Click any row to load that trial across the KPIs, Equity & Drawdown graphs, Risk Sentinel Audit, and Tab 2 Quant Educator cards.",
      "Compare 'synthetic_fixture' rows (offline simulated market labs) with 'alpaca_iex' rows (real 2021-2026 US ETF market history). Notice how Trial #4 (XLK-QQQ pairs) traded 162 times on synthetic data but wisely took 0 trades on real Alpaca data when its cointegration test saw the pair wasn't stationary!"
    ],
    why: "If an AI researcher tries 50 variations and hides the 49 losers, you will fund an overfit mirage. Counting every trial N keeps Deflated Sharpe honest."
  },
  risk_audit: {
    title: "Risk Sentinel — Gate 2 Independent Red-Team Audit",
    what: "An automated 6-point adversarial checklist operated by our Chief Risk Officer SOUL. If even ONE check fails, the bot receives a VETO and cannot advance to Gate 2/3/4.",
    how: [
      "Green PASS badges clear institutional thresholds; Red VETO badges pinpoint the exact weakness (e.g., t-Stat < 2.0, negative factor alpha, drawdown > 12%, friction eating >55% of gains, or running on synthetic data instead of real Alpaca bars)."
    ],
    why: "Separates creative research ('what might make money?') from cold survival auditing ('can we prove this isn't noise, beta, or a cost trap?')."
  },
  gate_pipeline: {
    title: "5-Gate Strategy Promotion Pipeline",
    what: "Tracks where each registered bot sits on our mandatory 5-step safety ladder from initial idea to real capital.",
    how: [
      "G0_RFC (written hypothesis) -> G1_BACKTEST (walk-forward tested) -> G2_RISK_APPROVED (passed all 6 Risk Sentinel checks on real market data) -> G3_SIM_SOAK (3-4+ weeks of live-quote paper trading) -> G4_LIVE (Quant Educator co-sign + your manual live unlock)."
    ],
    why: "Guarantees no bot ever touches your brokerage capital until its code, risk limits, and live execution friction have been proven over weeks of real market data."
  },
  soak_nav: {
    title: "Gate 3 Automatic Paper-Soak Snapshots",
    what: "Live time-series log of your forward paper-simulation portfolio, recorded automatically by the background scheduler every N seconds.",
    how: [
      "Tracks exact share holdings marked to latest market mid-prices, current Gross Exposure (0% = sitting safely in cash), GARCH forecast volatility, and daily bad-day Expected Shortfall (ES_95)."
    ],
    why: "Lets us verify over several weeks that live data feeds, state persistence, and risk sizing behave identically to historical expectations."
  },
  shortfall_blotter: {
    title: "Order & Implementation Shortfall Blotter",
    what: "Trade-by-trade execution tape comparing the fair Mid Price at the moment a signal fired against the actual Fill Price after crossing the bid-ask spread and market impact.",
    how: [
      "Inspect Spread (bps) and Impact (bps) alongside Shortfall ($): positive shortfall is the exact dollar friction paid to liquidity providers on that trade."
    ],
    why: "Execution is where high-turnover quant bots silently leak their edge. Tracking shortfall on every paper fill ensures zero surprises when going live."
  },
  educator_box: {
    title: "Quant Educator — Live Worked Arithmetic",
    what: "Takes the exact outputs of your currently selected trial and walks through the underlying math step by step in plain English, bridging each concept to long-term equity investing.",
    how: [
      "Select different trials on Tab 1 (for example, Trial #2 vs. Trial #3) and return here to compare how the worked numbers change."
    ],
    why: "Enforces our Charter's Zero Black Boxes mandate: you own both the tool and the mathematical intuition behind every number."
  },
  glossary_box: {
    title: "Interactive Quantitative Glossary",
    what: "Complete searchable reference of every metric, statistical test, execution cost term, and governance gate used across the platform.",
    how: [
      "Type any keyword into the search bar to filter definitions, formulas, and practical rules of thumb."
    ],
    why: "Gives you an always-available reference manual right inside the tool."
  },
  souls_box: {
    title: "Micro-Fund Desk Roster & SOUL Governance",
    what: "Lists the 7 specialized AI agent positions running your micro-fund, their assigned Gemini 4 models, thinking effort levels, and institutional checks and balances.",
    how: [
      "Notice how Alpha Researcher proposes signals, Risk Sentinel holds unilateral veto power, Execution Trader guards slippage, and Quant Educator co-signs your comprehension before Gate 4."
    ],
    why: "Prevents confirmation bias by ensuring no single agent designs a strategy and approves its own risk."
  },
  fund_log: {
    title: "#fund-desk-decisions — Multi-Agent Decision Thread",
    what: "A Slack-inspired, append-only conversation thread recording every decision made by all 7 micro-fund agent personas across data syncs, walk-forward backtests, Gate 2 risk audits, Gate 3 paper-soak ticks, and retrospectives.",
    how: [
      "Each persona has its own circular icon, color ring, and chat bubble containing two strict parts: (1) an embedded monospace One-Liner carrying all critical numbers (tickers, weights, Sharpe, t-Stat, DSR, Alpha, MaxDD, fill prices, spread, impact, shortfall, or gate state), and (2) one conversational paragraph below explaining WHY the persona made that decision.",
      "Click any persona's circular avatar in the top-right stack (or the filter chips below the channel bar) to isolate one seat, toggle between Chronological (#1 -> Latest) and Newest First, or click 'Inspect Trial #X' inside any bubble to jump straight to its interactive graphs on Tab 1."
    ],
    why: "Makes reading the desk's quantitative debate as effortless as scanning a Slack thread—giving you full transparency with zero black-box steps."
  },
  automation_controls: {
    title: "Autonomous Desk Switches & Cadence",
    what: "Live ON/OFF switches for the two autonomous layers of the micro-fund: Plane 1 (deterministic paper-soak runtime ticking every N seconds) and Plane 2 (scheduled AI agent R&D sprints and Friday retrospectives).",
    how: [
      "Flip the Master Automation Switch OFF to immediately pause background ticks without shutting down the Cockpit.",
      "Keep Max Trials / Sprint small (2-5) so scheduled R&D sprints don't inflate TRIALS N and raise your Luck Sharpe hurdle (SR0)."
    ],
    why: "Gives you instant human control over both paper execution frequency and AI research compute while keeping live real-money trading air-gapped."
  },
  ai_providers: {
    title: "Local CLI & Direct Cloud AI Connections",
    what: "Lets you power your 7 agent SOULs using local signed-in CLI tools (Local Antigravity CLI, Claude Code CLI) or direct API keys (Google Gemini, Anthropic Claude, OpenAI).",
    how: [
      "For Local CLIs, click 'Test CLI' to verify your local `agy` or `claude` binary responds, or paste a custom executable path.",
      "For Cloud APIs, enter your key and click 'Save Key'. Keys are written strictly to your local git-ignored `.env` file and masked on screen — they are never placed in tracked repository files."
    ],
    why: "Prevents vendor lock-in and lets you run the desk with whichever local subscription or API provider you prefer."
  },
  agent_routing: {
    title: "Per-Agent Model & Reasoning Effort Routing",
    what: "Maps each of the 7 micro-fund SOULs to a specific provider, model ID, and reasoning effort tier (Low, Medium, High).",
    how: [
      "Use the 1-Click Desk Presets to switch all 7 seats to curated Gemini, Claude, or OpenAI defaults in one click, or mix-and-match providers per seat (for example, o3 High on Risk Sentinel and Claude Sonnet on Systems Architect)."
    ],
    why: "Matches heavy reasoning models to high-stakes seats (CIO, Alpha Researcher, Risk Sentinel) and fast, cost-efficient models to routine telemetry (Performance Analyst)."
  }
};

/* =========================================================================
   3. STATE & SYNCHRONIZED INTERACTIVE CHART ENGINE (Zoom, Pan, Hover)
   ========================================================================= */
const STATE = {
  overview: null,
  selectedTrialId: null,
  selectedTrialData: null,
  curve: [],
  seriesVisible: { net: true, gross: true, spy: true },
  equityYMode: "usd",
  activeRangePreset: "ALL",
  zoomStart: 0,     // inclusive index
  zoomEnd: 0,       // inclusive index
  hoverIdx: null,
  isDragging: false,
  dragStartX: 0,
  dragStartWindow: [0, 0],
  nextTickCountdown: null,
  nextAiRunCountdown: null,
  logAgentFilter: "all",
  logChronological: true,
  settings: null,
  settingsRendered: false,
  settingsDirty: false
};

function pct(v) { return (Number(v) * 100).toFixed(2) + "%"; }
function spct(v) { const n = Number(v) * 100; return (n >= 0 ? "+" : "") + n.toFixed(2) + "%"; }
function usd(v) {
  return "$" + Number(v).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
}

function parseIsoDate(isoTs) {
  const raw = String(isoTs || "").trim();
  if (!raw) return null;
  const dt = new Date(raw);
  return Number.isNaN(dt.getTime()) ? null : dt;
}

function getBrowserTzShort() {
  try {
    const parts = new Intl.DateTimeFormat(undefined, { timeZoneName: "short" }).formatToParts(new Date());
    const tz = parts.find(p => p.type === "timeZoneName");
    return tz ? tz.value : "Local";
  } catch (_) {
    return "Local";
  }
}

function formatLocalDateKey(isoTs) {
  const dt = parseIsoDate(isoTs);
  if (!dt) return String(isoTs || "").slice(0, 10);
  const y = dt.getFullYear();
  const m = String(dt.getMonth() + 1).padStart(2, "0");
  const d = String(dt.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function formatLocalDay(isoTs) {
  const dt = parseIsoDate(isoTs);
  if (!dt) return String(isoTs || "Session");
  return new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", year: "numeric" }).format(dt);
}

function formatLocalTime(isoTs) {
  const dt = parseIsoDate(isoTs);
  if (!dt) return String(isoTs || "");
  return new Intl.DateTimeFormat(undefined, {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    timeZoneName: "short"
  }).format(dt);
}

function formatLocalDateTime(isoTs) {
  const dt = parseIsoDate(isoTs);
  if (!dt) return String(isoTs || "");
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    timeZoneName: "short"
  }).format(dt);
}

function formatCountdownHm(totalSeconds) {
  if (totalSeconds == null || Number.isNaN(Number(totalSeconds))) return "";
  const s = Math.max(0, Math.floor(Number(totalSeconds)));
  const days = Math.floor(s / 86400);
  const hrs = Math.floor((s % 86400) / 3600);
  const mins = Math.floor((s % 3600) / 60);
  if (days > 0) return `${days}d ${hrs}h ${mins}m`;
  if (hrs > 0) return `${hrs}h ${mins}m`;
  if (mins > 0) return `${mins}m`;
  return "<1m";
}

function switchTab(name, btn) {
  document.querySelectorAll(".tab").forEach(el => el.classList.remove("active"));
  document.querySelectorAll("nav button.tab-btn").forEach(el => el.classList.remove("active"));
  document.getElementById("tab-" + name).classList.add("active");
  btn.classList.add("active");
}

function openHelp(topicKey) {
  const t = HELP_TOPICS[topicKey] || HELP_TOPICS.screen_guide;
  document.getElementById("help-modal-title").textContent = t.title;
  const bullets = (t.how || []).map(item => `<li>${enrichTextWithTooltips(item)}</li>`).join("");
  document.getElementById("help-modal-body").innerHTML = `
    <div class="modal-section">
      <h4>What Is Happening Here?</h4>
      <p>${enrichTextWithTooltips(t.what)}</p>
    </div>
    <div class="modal-section">
      <h4>How to Read &amp; Use It</h4>
      <ul>${bullets}</ul>
    </div>
    <div class="modal-section" style="margin-bottom:0;">
      <h4>Why It Matters for Your Portfolio</h4>
      <p>${enrichTextWithTooltips(t.why)}</p>
    </div>
  `;
  document.getElementById("help-modal").classList.add("open");
}

function closeHelp() {
  document.getElementById("help-modal").classList.remove("open");
}
document.addEventListener("keydown", e => { if (e.key === "Escape") closeHelp(); });

/* Tooltip Positioning */
const ttEl = document.getElementById("term-tooltip");
document.addEventListener("mouseover", e => {
  const target = e.target.closest(".term");
  if (!target) {
    ttEl.style.display = "none";
    return;
  }
  const key = target.dataset.term;
  const info = GLOSSARY[key];
  if (!info) return;
  ttEl.innerHTML = `
    <div class="tt-title"><span>${info.title}</span><span class="tt-rfc">${info.rfc}</span></div>
    <div class="tt-body">${info.body}</div>
    <div class="tt-guide">${info.guide}</div>
  `;
  ttEl.style.display = "block";
  positionTooltip(e);
});
document.addEventListener("mousemove", e => {
  if (ttEl.style.display === "block") positionTooltip(e);
});
function positionTooltip(e) {
  const pad = 14;
  const rect = ttEl.getBoundingClientRect();
  let x = e.clientX + pad;
  let y = e.clientY + pad;
  if (x + rect.width > window.innerWidth - 12) x = e.clientX - rect.width - pad;
  if (y + rect.height > window.innerHeight - 12) y = e.clientY - rect.height - pad;
  ttEl.style.left = Math.max(8, x) + "px";
  ttEl.style.top = Math.max(8, y) + "px";
}

/* Series Toggle & Synchronized Zoom / Pan */
function toggleSeries(key) {
  STATE.seriesVisible[key] = !STATE.seriesVisible[key];
  const leg = document.getElementById("leg-" + key);
  if (leg) leg.classList.toggle("muted-series", !STATE.seriesVisible[key]);
  drawCharts();
}

function updateRangePresetButtons() {
  document.querySelectorAll("#range-preset-bar button").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.range === STATE.activeRangePreset);
  });
}

function setEquityYMode(mode) {
  STATE.equityYMode = mode;
  document.querySelectorAll("#ymode-bar button").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.ymode === mode);
  });
  drawCharts();
}

function applyDatePreset(preset) {
  const n = STATE.curve.length;
  if (n < 2) return;
  let s = 0;
  let e = n - 1;
  if (preset === "6M") {
    s = Math.max(0, n - 126);
  } else if (preset === "1Y") {
    s = Math.max(0, n - 252);
  } else if (preset === "2Y") {
    s = Math.max(0, n - 504);
  } else if (preset === "YTD") {
    const lastYr = String(STATE.curve[n - 1].t || "").slice(0, 4);
    const idx = STATE.curve.findIndex(p => String(p.t || "").startsWith(lastYr));
    s = idx >= 0 ? idx : Math.max(0, n - 126);
  } else if (preset === "2022") {
    const first22 = STATE.curve.findIndex(p => String(p.t || "") >= "2022-01-01");
    let last22 = -1;
    for (let i = n - 1; i >= 0; i--) {
      if (String(STATE.curve[i].t || "") <= "2022-12-31T23:59:59Z") {
        last22 = i;
        break;
      }
    }
    if (first22 >= 0 && last22 > first22) {
      s = first22;
      e = last22;
    }
  }
  STATE.zoomStart = s;
  STATE.zoomEnd = e;
  STATE.hoverIdx = null;
  STATE.activeRangePreset = preset;
  updateRangePresetButtons();
  drawCharts();
}

function resetZoom() {
  const n = STATE.curve.length;
  STATE.zoomStart = 0;
  STATE.zoomEnd = Math.max(0, n - 1);
  STATE.hoverIdx = null;
  STATE.activeRangePreset = "ALL";
  updateRangePresetButtons();
  drawCharts();
}

function zoomChart(factor, anchorRatio = 0.5) {
  const n = STATE.curve.length;
  if (n < 4) return;
  const curSpan = Math.max(4, STATE.zoomEnd - STATE.zoomStart);
  const newSpan = Math.min(n - 1, Math.max(8, Math.round(curSpan * factor)));
  const anchor = STATE.zoomStart + curSpan * anchorRatio;
  let s = Math.round(anchor - newSpan * anchorRatio);
  let e = s + newSpan;
  if (s < 0) { e -= s; s = 0; }
  if (e > n - 1) { s -= (e - (n - 1)); e = n - 1; }
  STATE.zoomStart = Math.max(0, s);
  STATE.zoomEnd = Math.min(n - 1, e);
  STATE.activeRangePreset = (STATE.zoomStart === 0 && STATE.zoomEnd === n - 1) ? "ALL" : "";
  updateRangePresetButtons();
  drawCharts();
}

function positionReadoutSmart(readoutEl, hoverRatio) {
  if (!readoutEl) return;
  if (window.innerWidth <= 680) {
    readoutEl.style.left = "";
    readoutEl.style.right = "";
    return;
  }
  if (hoverRatio < 0.52) {
    readoutEl.style.left = "auto";
    readoutEl.style.right = "16px";
  } else {
    readoutEl.style.left = "84px";
    readoutEl.style.right = "auto";
  }
}

function getVisibleSlice() {
  if (!STATE.curve.length) return [];
  return STATE.curve.slice(STATE.zoomStart, STATE.zoomEnd + 1);
}

function drawCharts() {
  drawEquityChart();
  drawDrawdownChart();
}

function _mapYValue(rawDollar) {
  if (STATE.equityYMode === "pct") return ((rawDollar / 100000) - 1) * 100;
  if (STATE.equityYMode === "log") return Math.log(Math.max(rawDollar, 1));
  return rawDollar;
}

function _formatYTick(mappedVal) {
  if (STATE.equityYMode === "pct") return (mappedVal >= 0 ? "+" : "") + mappedVal.toFixed(1) + "%";
  if (STATE.equityYMode === "log") return usd(Math.exp(mappedVal));
  return usd(mappedVal);
}

function drawEquityChart() {
  const svg = document.getElementById("equity-svg");
  const readout = document.getElementById("equity-readout");
  const slice = getVisibleSlice();
  if (slice.length < 2) {
    svg.innerHTML = `<text x="320" y="140" fill="#94a3b8" text-anchor="middle" font-size="13">No walk-forward trial curve loaded.</text>`;
    readout.style.display = "none";
    return;
  }

  const ox = 80, oy = 18, W = 544, H = 224;
  let vals = [];
  slice.forEach(p => {
    if (STATE.seriesVisible.net) vals.push(_mapYValue(p.net));
    if (STATE.seriesVisible.gross) vals.push(_mapYValue(p.gross));
    if (STATE.seriesVisible.spy && p.spy != null) vals.push(_mapYValue(p.spy));
  });
  if (!vals.length) vals = slice.map(p => _mapYValue(p.net));

  const minV = Math.min(...vals);
  const maxV = Math.max(...vals);
  const pad = Math.max((maxV - minV) * 0.06, STATE.equityYMode === "log" ? 0.005 : (STATE.equityYMode === "pct" ? 0.5 : 400));
  const lo = minV - pad;
  const hi = maxV + pad;
  const span = Math.max(hi - lo, 1e-6);

  const xOf = i => ox + (i / (slice.length - 1)) * W;
  const yOf = rawDollar => oy + H - ((_mapYValue(rawDollar) - lo) / span) * H;
  const poly = (key) => slice
    .map((p, i) => p[key] != null ? `${xOf(i).toFixed(1)},${yOf(p[key]).toFixed(1)}` : null)
    .filter(Boolean)
    .join(" ");

  // #2: High-stress market regime shading (SPY 20d realized vol >= 24%)
  let stressBands = "";
  let bandStart = null;
  for (let i = 0; i < slice.length; i++) {
    if (slice[i].stress && bandStart === null) {
      bandStart = i;
    } else if ((!slice[i].stress || i === slice.length - 1) && bandStart !== null) {
      const endIdx = slice[i].stress ? i : i - 1;
      const bx = xOf(bandStart);
      const bw = Math.max(2.0, xOf(endIdx) - bx);
      stressBands += `<rect x="${bx.toFixed(1)}" y="${oy}" width="${bw.toFixed(1)}" height="${H}" fill="rgba(251, 113, 133, 0.075)" />`;
      bandStart = null;
    }
  }

  // #5: Shaded Friction-Drag Ribbon (Gross - Net)
  let frictionRibbon = "";
  if (STATE.seriesVisible.net && STATE.seriesVisible.gross) {
    const topPts = slice.map((p, i) => `${xOf(i).toFixed(1)},${yOf(p.gross).toFixed(1)}`);
    const botPts = slice.map((p, i) => `${xOf(i).toFixed(1)},${yOf(p.net).toFixed(1)}`).reverse();
    frictionRibbon = `<polygon points="${topPts.concat(botPts).join(' ')}" fill="rgba(251, 191, 36, 0.16)" />`;
  }

  // #2: RiskSentinel Circuit-Breaker Halt Markers
  let haltMarkers = "";
  slice.forEach((p, i) => {
    if (p.halt) {
      const mx = xOf(i);
      const labelX = Math.min(ox + W - 78, Math.max(ox + 4, mx - 34));
      haltMarkers += `
        <line x1="${mx.toFixed(1)}" y1="${oy}" x2="${mx.toFixed(1)}" y2="${oy+H}" stroke="#fbbf24" stroke-width="1.6" stroke-dasharray="4 3" />
        <rect x="${labelX.toFixed(1)}" y="${oy+3}" width="74" height="16" rx="4" fill="rgba(251, 191, 36, 0.22)" stroke="#fbbf24" stroke-width="0.9" />
        <text x="${(labelX + 37).toFixed(1)}" y="${oy+14}" fill="#fde68a" font-family="monospace" font-size="9.5" font-weight="700" text-anchor="middle">HALT</text>
      `;
    }
  });

  const t0 = formatLocalDateKey(slice[0].t);
  const tMid = formatLocalDateKey(slice[Math.floor(slice.length / 2)].t);
  const t1 = formatLocalDateKey(slice[slice.length - 1].t);

  const isZoomed = STATE.zoomStart > 0 || STATE.zoomEnd < STATE.curve.length - 1;
  document.getElementById("zoom-range-label").textContent =
    isZoomed ? `Zoomed: ${t0} → ${t1} (${slice.length} pts)` : `Full window: ${t0} → ${t1}`;

  let hoverMarkup = "";
  if (STATE.hoverIdx != null && STATE.hoverIdx >= 0 && STATE.hoverIdx < slice.length) {
    const p = slice[STATE.hoverIdx];
    const hx = xOf(STATE.hoverIdx);
    const hy = yOf(p.net);
    const hoverRatio = STATE.hoverIdx / Math.max(slice.length - 1, 1);
    hoverMarkup += `<line x1="${hx.toFixed(1)}" y1="${oy}" x2="${hx.toFixed(1)}" y2="${oy+H}" stroke="#475569" stroke-width="1.2" stroke-dasharray="3 3" />`;
    if (STATE.seriesVisible.spy && p.spy != null) {
      hoverMarkup += `<circle cx="${hx.toFixed(1)}" cy="${yOf(p.spy).toFixed(1)}" r="3.8" fill="#c084fc" />`;
    }
    if (STATE.seriesVisible.gross) {
      hoverMarkup += `<circle cx="${hx.toFixed(1)}" cy="${yOf(p.gross).toFixed(1)}" r="3.8" fill="#94a3b8" />`;
    }
    if (STATE.seriesVisible.net) {
      hoverMarkup += `<circle cx="${hx.toFixed(1)}" cy="${hy.toFixed(1)}" r="4.6" fill="#38bdf8" stroke="#030509" stroke-width="1.5" />`;
    }
    const netPct = spct((p.net / 100000) - 1);
    const spyLine = p.spy != null ? ` · <span style="color:#c084fc">SPY: ${usd(p.spy)} (${spct((p.spy/100000)-1)})</span>` : "";
    const tagLine = (p.halt || p.stress)
      ? `<div style="color:#fbbf24; margin-top:2px;">${p.halt ? "⚡ " + p.halt : ""}${p.halt && p.stress ? " · " : ""}${p.stress ? "High-Stress Market Regime (SPY Vol ≥ 24%)" : ""}</div>`
      : "";
    readout.innerHTML = `
      <div><strong>${formatLocalDateKey(p.t)}</strong> · <span style="color:#38bdf8">Net: ${usd(p.net)} (${netPct})</span></div>
      <div style="color:#cbd5e1">Gross: ${usd(p.gross)} · Friction Drag: ${usd(p.friction_usd || (p.gross - p.net))}${spyLine}</div>
      ${tagLine}
    `;
    positionReadoutSmart(readout, hoverRatio);
    readout.style.display = "block";
  } else {
    readout.style.display = "none";
  }

  svg.innerHTML = `
    ${stressBands}
    <line x1="${ox}" y1="${oy}" x2="${ox+W}" y2="${oy}" stroke="#162238" stroke-width="1" />
    <line x1="${ox}" y1="${oy+H/2}" x2="${ox+W}" y2="${oy+H/2}" stroke="#162238" stroke-width="1" />
    <line x1="${ox}" y1="${oy+H}" x2="${ox+W}" y2="${oy+H}" stroke="#1e2d47" stroke-width="1" />
    <text x="${ox-8}" y="${oy+4}" fill="#cbd5e1" font-family="monospace" font-size="10.5" text-anchor="end">${_formatYTick(hi)}</text>
    <text x="${ox-8}" y="${oy+H/2+4}" fill="#94a3b8" font-family="monospace" font-size="10.5" text-anchor="end">${_formatYTick((hi+lo)/2)}</text>
    <text x="${ox-8}" y="${oy+H}" fill="#cbd5e1" font-family="monospace" font-size="10.5" text-anchor="end">${_formatYTick(lo)}</text>
    <text x="${ox}" y="264" fill="#94a3b8" font-family="monospace" font-size="10.5">${t0}</text>
    <text x="${ox+W/2}" y="264" fill="#64748b" font-family="monospace" font-size="10.5" text-anchor="middle">${tMid}</text>
    <text x="${ox+W}" y="264" fill="#94a3b8" font-family="monospace" font-size="10.5" text-anchor="end">${t1}</text>
    ${frictionRibbon}
    ${STATE.seriesVisible.spy ? `<polyline fill="none" stroke="#c084fc" stroke-opacity="0.78" stroke-width="1.7" points="${poly('spy')}" />` : ""}
    ${STATE.seriesVisible.gross ? `<polyline fill="none" stroke="#94a3b8" stroke-width="1.6" stroke-dasharray="5 3" points="${poly('gross')}" />` : ""}
    ${STATE.seriesVisible.net ? `<polyline fill="none" stroke="#38bdf8" stroke-width="2.5" points="${poly('net')}" />` : ""}
    ${haltMarkers}
    ${hoverMarkup}
  `;
}

function drawDrawdownChart() {
  const svg = document.getElementById("dd-svg");
  const readout = document.getElementById("dd-readout");
  const slice = getVisibleSlice();
  if (slice.length < 2) {
    svg.innerHTML = "";
    readout.style.display = "none";
    return;
  }

  const ox = 80, oy = 16, W = 544, H = 178;
  const dds = slice.map(p => Number(p.dd || 0));
  const worst = Math.min(...dds, -0.13);
  const lo = worst * 1.05;
  const hi = 0.002;
  const span = Math.max(hi - lo, 0.01);

  const xOf = i => ox + (i / (slice.length - 1)) * W;
  const yOf = v => oy + H - ((v - lo) / span) * H;
  const yZero = yOf(0);
  const yLimit = yOf(-0.12);

  const linePts = dds.map((d, i) => `${xOf(i).toFixed(1)},${yOf(d).toFixed(1)}`).join(" ");
  const areaPts = `${xOf(0).toFixed(1)},${yZero.toFixed(1)} ${linePts} ${xOf(slice.length - 1).toFixed(1)},${yZero.toFixed(1)}`;

  let haltMarkers = "";
  slice.forEach((p, i) => {
    if (p.halt) {
      const mx = xOf(i);
      haltMarkers += `<line x1="${mx.toFixed(1)}" y1="${oy}" x2="${mx.toFixed(1)}" y2="${oy+H}" stroke="#fbbf24" stroke-width="1.6" stroke-dasharray="4 3" />`;
    }
  });

  const t0 = formatLocalDateKey(slice[0].t);
  const t1 = formatLocalDateKey(slice[slice.length - 1].t);
  document.getElementById("dd-worst-label").textContent =
    `Worst DD in view: ${(Math.min(...dds) * 100).toFixed(2)}% (Limit: -12.00%)`;

  let hoverMarkup = "";
  if (STATE.hoverIdx != null && STATE.hoverIdx >= 0 && STATE.hoverIdx < slice.length) {
    const p = slice[STATE.hoverIdx];
    const d = Number(p.dd || 0);
    const hx = xOf(STATE.hoverIdx);
    const hy = yOf(d);
    const hoverRatio = STATE.hoverIdx / Math.max(slice.length - 1, 1);
    hoverMarkup = `
      <line x1="${hx.toFixed(1)}" y1="${oy}" x2="${hx.toFixed(1)}" y2="${oy+H}" stroke="#475569" stroke-width="1.2" stroke-dasharray="3 3" />
      <circle cx="${hx.toFixed(1)}" cy="${hy.toFixed(1)}" r="4.5" fill="#fb7185" stroke="#030509" stroke-width="1.5" />
    `;
    const headroom = ((-0.12 - d) * 100);
    const haltTag = p.halt ? ` · <span style="color:#fde68a">⚡ ${p.halt}</span>` : "";
    readout.innerHTML = `
      <strong>${formatLocalDateKey(p.t)}</strong> · <span style="color:#fb7185">Drawdown: ${(d*100).toFixed(2)}%</span>
      · <span style="color:#fbbf24">${headroom <= 0 ? Math.abs(headroom).toFixed(2) + '% before -12% halt' : 'BREACHED -12% HALT'}</span>${haltTag}
    `;
    positionReadoutSmart(readout, hoverRatio);
    readout.style.display = "block";
  } else {
    readout.style.display = "none";
  }

  svg.innerHTML = `
    <line x1="${ox}" y1="${yZero.toFixed(1)}" x2="${ox+W}" y2="${yZero.toFixed(1)}" stroke="#1e2d47" stroke-width="1" />
    <line x1="${ox}" y1="${yLimit.toFixed(1)}" x2="${ox+W}" y2="${yLimit.toFixed(1)}" stroke="#fbbf24" stroke-width="1.4" stroke-dasharray="5 4" />
    <text x="${ox-8}" y="${yZero+4}" fill="#cbd5e1" font-family="monospace" font-size="10.5" text-anchor="end">0.0%</text>
    <text x="${ox-8}" y="${yLimit+4}" fill="#fbbf24" font-family="monospace" font-size="10.5" text-anchor="end">-12.0%</text>
    <text x="${ox-8}" y="${oy+H}" fill="#94a3b8" font-family="monospace" font-size="10.5" text-anchor="end">${(lo*100).toFixed(1)}%</text>
    <text x="${ox}" y="214" fill="#94a3b8" font-family="monospace" font-size="10.5">${t0}</text>
    <text x="${ox+W}" y="214" fill="#94a3b8" font-family="monospace" font-size="10.5" text-anchor="end">${t1}</text>
    <polygon points="${areaPts}" fill="rgba(251, 113, 133, 0.17)" />
    <polyline fill="none" stroke="#fb7185" stroke-width="2.1" points="${linePts}" />
    ${haltMarkers}
    ${hoverMarkup}
  `;
}

function attachChartInteractions(stageId) {
  const stage = document.getElementById(stageId);
  const oxRatio = 80 / 640;
  const wRatio = 544 / 640;

  function ratioFromClientX(clientX) {
    const rect = stage.getBoundingClientRect();
    const rel = (clientX - rect.left) / Math.max(rect.width, 1);
    return Math.min(1, Math.max(0, (rel - oxRatio) / wRatio));
  }

  stage.addEventListener("mousemove", e => {
    const sliceLen = STATE.zoomEnd - STATE.zoomStart + 1;
    if (sliceLen < 2) return;
    if (STATE.isDragging) {
      const rect = stage.getBoundingClientRect();
      const dxPx = e.clientX - STATE.dragStartX;
      const ptsShift = Math.round((-dxPx / Math.max(rect.width * wRatio, 1)) * sliceLen);
      const span = STATE.dragStartWindow[1] - STATE.dragStartWindow[0];
      let s = STATE.dragStartWindow[0] + ptsShift;
      let end = s + span;
      if (s < 0) { end -= s; s = 0; }
      if (end > STATE.curve.length - 1) { s -= (end - (STATE.curve.length - 1)); end = STATE.curve.length - 1; }
      STATE.zoomStart = Math.max(0, s);
      STATE.zoomEnd = Math.min(STATE.curve.length - 1, end);
      STATE.activeRangePreset = "";
      updateRangePresetButtons();
      drawCharts();
      return;
    }
    const r = ratioFromClientX(e.clientX);
    STATE.hoverIdx = Math.round(r * (sliceLen - 1));
    drawCharts();
  });

  stage.addEventListener("mouseleave", () => {
    if (!STATE.isDragging) {
      STATE.hoverIdx = null;
      drawCharts();
    }
  });

  stage.addEventListener("mousedown", e => {
    STATE.isDragging = true;
    STATE.dragStartX = e.clientX;
    STATE.dragStartWindow = [STATE.zoomStart, STATE.zoomEnd];
  });

  stage.addEventListener("wheel", e => {
    e.preventDefault();
    const r = ratioFromClientX(e.clientX);
    zoomChart(e.deltaY < 0 ? 0.80 : 1.25, r);
  }, { passive: false });

  // #8: Smooth touch scrubbing for phones (375px-680px)
  stage.addEventListener("touchstart", e => {
    const sliceLen = STATE.zoomEnd - STATE.zoomStart + 1;
    if (sliceLen < 2 || !e.touches.length) return;
    const r = ratioFromClientX(e.touches[0].clientX);
    STATE.hoverIdx = Math.round(r * (sliceLen - 1));
    drawCharts();
  }, { passive: true });

  stage.addEventListener("touchmove", e => {
    const sliceLen = STATE.zoomEnd - STATE.zoomStart + 1;
    if (sliceLen < 2 || !e.touches.length) return;
    const r = ratioFromClientX(e.touches[0].clientX);
    STATE.hoverIdx = Math.round(r * (sliceLen - 1));
    drawCharts();
  }, { passive: true });

  stage.addEventListener("touchend", () => {
    STATE.hoverIdx = null;
    drawCharts();
  }, { passive: true });
}

window.addEventListener("mouseup", () => { STATE.isDragging = false; });
attachChartInteractions("equity-stage");
attachChartInteractions("dd-stage");

/* =========================================================================
   4. DATA BINDING, TRIAL SELECTION & GLOSSARY RENDERER
   ========================================================================= */
function renderKpiStrip() {
  const ov = STATE.overview;
  if (!ov) return;
  const t = STATE.selectedTrialData ? STATE.selectedTrialData.trial : (ov.trials[0] || null);
  const latestNav = ov.nav && ov.nav.length ? ov.nav[ov.nav.length - 1] : null;
  const totalShortfall = (ov.fills || []).reduce((acc, f) => acc + Number(f.shortfall_usd || 0), 0);

  document.getElementById("active-trial-banner").innerHTML = t
    ? `Active Inspection: <strong>Trial #${t.trial_id} · <code>${t.strategy_id}</code></strong> (<code>${t.timeframe}</code>, <span class="term" data-term="data_source">${t.data_source}</span>) out of <span class="term" data-term="trials_n">N = ${ov.trial_count}</span> logged trials`
    : `No research trials recorded yet`;

  document.getElementById("kpi-strip").innerHTML = `
    <div class="card">
      <div class="card-subtitle"><span class="term" data-term="sharpe">Walk-Forward Sharpe</span> (Trial ${t ? '#' + t.trial_id : '—'})</div>
      <div class="kpi">${t ? t.sharpe_annual.toFixed(2) : "—"}</div>
      <div class="kpi-meta">
        <span><span class="term" data-term="t_stat">t-Stat</span>: <strong>${t ? t.sharpe_t_stat.toFixed(2) : "—"}</strong></span>
        <span><span class="term" data-term="sr0">Luck SR0</span>: ${t ? t.expected_max_sr.toFixed(2) : "—"}</span>
        <span><span class="term" data-term="deflated_sharpe">DSR</span>: ${t ? pct(t.deflated_sharpe) : "—"}</span>
      </div>
    </div>

    <div class="card">
      <div class="card-subtitle"><span class="term" data-term="ff_alpha">Fama-French Net Alpha</span></div>
      <div class="kpi">${t ? spct(t.alpha_annual) : "—"}</div>
      <div class="kpi-meta">
        <span><span class="term" data-term="cagr">CAGR</span>: <strong>${t ? spct(t.cagr) : "—"}</strong></span>
        <span><span class="term" data-term="beta_mkt">Beta MKT</span>: ${t ? t.beta_mkt.toFixed(2) : "—"}</span>
      </div>
    </div>

    <div class="card">
      <div class="card-subtitle">Selected Trial Tail Risk &amp; <span class="term" data-term="max_drawdown">MaxDD</span></div>
      <div class="kpi">${t ? pct(t.max_drawdown) : "—"}</div>
      <div class="kpi-meta">
        <span><span class="term" data-term="es_95">ES_95</span>: <strong>${t ? usd(t.es_95_usd) : "—"}</strong>/day</span>
        <span><span class="term" data-term="shortfall">Shortfall</span>: ${t ? usd(t.total_shortfall_usd) : "—"}</span>
      </div>
    </div>

    <div class="card">
      <div class="card-subtitle"><span class="term" data-term="gate_3">Gate 3 Auto-Soak</span> Equity</div>
      <div class="kpi">${latestNav ? usd(latestNav.equity) : "$100,000.00"}</div>
      <div class="kpi-meta">
        <span>Fills: <strong>${ov.fills.length}</strong></span>
        <span>Soak <span class="term" data-term="shortfall">Shortfall</span>: ${usd(totalShortfall)}</span>
      </div>
    </div>
  `;
}

async function selectTrial(trialId, preserveZoom = false) {
  const prevId = STATE.selectedTrialId;
  const res = await fetch("/api/trials/" + trialId);
  if (!res.ok) return;
  const data = await res.json();
  STATE.selectedTrialId = Number(trialId);
  STATE.selectedTrialData = data;
  STATE.curve = data.trial.equity_curve || [];

  if (!preserveZoom || prevId !== STATE.selectedTrialId || STATE.zoomEnd >= STATE.curve.length) {
    STATE.zoomStart = 0;
    STATE.zoomEnd = Math.max(0, STATE.curve.length - 1);
    STATE.hoverIdx = null;
    STATE.activeRangePreset = "ALL";
    updateRangePresetButtons();
  }

  document.querySelectorAll("#trials-tbody tr").forEach(tr => {
    tr.classList.toggle("selected-row", Number(tr.dataset.tid) === STATE.selectedTrialId);
  });

  document.getElementById("chart-title").innerHTML =
    `Trial #${data.trial.trial_id} · <code>${data.trial.strategy_id}</code> (${data.trial.timeframe}, <span class="term" data-term="data_source">${data.trial.data_source}</span>) — Equity &amp; Friction`;

  renderKpiStrip();
  drawCharts();

  const audit = data.trial.latest_audit;
  document.getElementById("audit-card-title").textContent =
    `Risk Sentinel — Gate 2 Audit for Trial #${data.trial.trial_id}`;
  const tbody = document.getElementById("audit-tbody");
  if (audit) {
    document.getElementById("audit-summary").innerHTML = enrichTextWithTooltips(audit.summary);
    tbody.innerHTML = audit.checks.map(c => `
      <tr>
        <td><strong>${enrichTextWithTooltips(c.name)}</strong></td>
        <td><span class="pill term ${c.passed ? 'safe' : 'bad'}" data-term="audit_verdict">${c.passed ? 'PASS' : 'VETO'}</span></td>
        <td class="num">${c.metric_value}</td>
        <td class="num">${c.threshold}</td>
        <td>${enrichTextWithTooltips(c.detail)}</td>
      </tr>
    `).join("");
  } else {
    tbody.innerHTML = "";
  }

  document.getElementById("edu-header").textContent =
    `Quant Educator — Worked Arithmetic for Trial #${data.trial.trial_id} (${data.trial.strategy_id})`;
  document.getElementById("edu-cards").innerHTML = (data.explanations || []).map(e => `
    <div class="edu-card">
      <h4><span>${enrichTextWithTooltips(e.metric)}</span><span class="pill">${e.rfc}</span></h4>
      <div><strong>Plain Meaning:</strong> ${enrichTextWithTooltips(e.plain_meaning)}</div>
      <pre>${e.worked_math}</pre>
      <div class="card-subtitle"><strong>Long-Term Investor (+10% Baseline) Bridge:</strong> ${enrichTextWithTooltips(e.discretionary_bridge)}</div>
    </div>
  `).join("");
}

function renderGlossary() {
  const q = (document.getElementById("glossary-filter").value || "").trim().toLowerCase();
  const entries = Object.entries(GLOSSARY).filter(([k, v]) =>
    !q || v.title.toLowerCase().includes(q) || v.body.toLowerCase().includes(q) || k.includes(q)
  );
  document.getElementById("glossary-grid").innerHTML = entries.map(([_, v]) => `
    <div class="glossary-card">
      <div style="display:flex; justify-content:space-between; gap:8px; margin-bottom:6px;">
        <strong>${v.title}</strong>
        <span class="pill" style="font-size:10.5px; padding:2px 8px;">${v.rfc}</span>
      </div>
      <div style="font-size:13px; color:var(--text-sec); margin-bottom:8px;">${v.body}</div>
      <div style="font-family:var(--mono); font-size:11.5px; color:var(--muted);">${v.guide}</div>
    </div>
  `).join("");
}

const SEAT_META = {
  "cio-orchestrator": {
    name: "CIO Orchestrator",
    role: "CIO · CHAIR",
    term: "seat_cio",
    color: "#38bdf8",
    soft: "rgba(56, 189, 248, 0.16)",
    border: "rgba(56, 189, 248, 0.36)",
    pill: "info",
    icon: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/></svg>`
  },
  "alpha-researcher": {
    name: "Alpha Researcher",
    role: "QUANT · R&D",
    term: "seat_alpha",
    color: "#c084fc",
    soft: "rgba(192, 132, 252, 0.16)",
    border: "rgba(192, 132, 252, 0.36)",
    pill: "",
    icon: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 3h6"/><path d="M10 3v5.4a2 2 0 0 1-.5 1.3L4.7 15.5A2.5 2.5 0 0 0 6.6 20h10.8a2.5 2.5 0 0 0 1.9-4.5l-4.8-5.8a2 2 0 0 1-.5-1.3V3"/><path d="M7.5 15h9"/></svg>`
  },
  "risk-sentinel": {
    name: "Risk Sentinel",
    role: "CRO · VETO",
    term: "seat_risk",
    color: "#4ade80",
    soft: "rgba(74, 222, 128, 0.16)",
    border: "rgba(74, 222, 128, 0.36)",
    pill: "safe",
    icon: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>`,
    vetoIcon: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>`
  },
  "execution-trader": {
    name: "Execution Trader",
    role: "EXEC · DESK",
    term: "seat_exec",
    color: "#fbbf24",
    soft: "rgba(251, 191, 36, 0.16)",
    border: "rgba(251, 191, 36, 0.36)",
    pill: "warn",
    icon: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>`
  },
  "performance-analyst": {
    name: "Performance Analyst",
    role: "NAV · RETRO",
    term: "seat_perf",
    color: "#2dd4bf",
    soft: "rgba(45, 212, 191, 0.16)",
    border: "rgba(45, 212, 191, 0.36)",
    pill: "",
    icon: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/><line x1="3" y1="20" x2="21" y2="20"/></svg>`
  },
  "quant-educator": {
    name: "Quant Educator",
    role: "TUTOR · GATE 4",
    term: "seat_edu",
    color: "#818cf8",
    soft: "rgba(129, 140, 248, 0.18)",
    border: "rgba(129, 140, 248, 0.38)",
    pill: "",
    icon: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/></svg>`
  },
  "systems-architect": {
    name: "Systems Architect",
    role: "INFRA · DATA",
    term: "seat_sys",
    color: "#94a3b8",
    soft: "rgba(148, 163, 184, 0.16)",
    border: "rgba(148, 163, 184, 0.36)",
    pill: "",
    icon: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/></svg>`
  }
};

function formatChatDay(isoTs) {
  return formatLocalDay(isoTs);
}

function formatChatTime(isoTs) {
  return formatLocalTime(isoTs);
}

function setLogAgentFilter(seat) {
  STATE.logAgentFilter = (STATE.logAgentFilter === seat && seat !== "all") ? "all" : seat;
  renderDecisionLog();
}

function toggleLogOrder() {
  STATE.logChronological = !STATE.logChronological;
  const btn = document.getElementById("log-order-btn");
  btn.textContent = STATE.logChronological
    ? "Order: Chronological (#1 → Latest)"
    : "Order: Newest First (Latest → #1)";
  renderDecisionLog();
}

async function jumpToTrialFromLog(trialId) {
  await selectTrial(trialId, false);
  switchTab("desk", document.getElementById("btn-tab-desk"));
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function renderDecisionLog() {
  const ov = STATE.overview;
  if (!ov) return;
  const allDecs = ov.decisions || [];
  const totalCount = ov.decision_count != null ? ov.decision_count : allDecs.length;

  document.getElementById("log-count-badge").textContent = String(totalCount);
  document.getElementById("log-header-count").textContent = String(totalCount);

  const personaSeats = [
    "cio-orchestrator",
    "alpha-researcher",
    "risk-sentinel",
    "execution-trader",
    "performance-analyst",
    "quant-educator",
    "systems-architect"
  ];

  // Top-right overlapping Slack member avatar stack
  const stackEl = document.getElementById("log-avatar-stack");
  if (stackEl) {
    stackEl.innerHTML = personaSeats.map(s => {
      const m = SEAT_META[s];
      const activeCls = STATE.logAgentFilter === s ? "active" : "";
      return `
        <button class="avatar-stack-btn term ${activeCls}"
                data-term="${m.term}"
                style="--seat-color:${m.color};"
                onclick="setLogAgentFilter('${s}')">
          ${m.icon}
        </button>
      `;
    }).join("");
  }

  // Filter pill bar with color dots & counts
  const filterSeats = ["all", ...personaSeats];
  document.getElementById("log-agent-filters").innerHTML = filterSeats.map(s => {
    const cnt = s === "all" ? allDecs.length : allDecs.filter(d => d.agent_seat === s).length;
    const activeCls = STATE.logAgentFilter === s ? "active" : "";
    if (s === "all") {
      return `
        <button class="persona-chip ${activeCls}" onclick="setLogAgentFilter('all')">
          <span>All Personas</span>
          <span class="persona-chip-count">${cnt}</span>
        </button>
      `;
    }
    const m = SEAT_META[s];
    return `
      <button class="persona-chip ${activeCls}"
              style="--seat-color:${m.color}; --seat-soft:${m.soft};"
              onclick="setLogAgentFilter('${s}')">
        <span class="persona-chip-dot"></span>
        <span>${m.name}</span>
        <span class="persona-chip-count">${cnt}</span>
      </button>
    `;
  }).join("");

  let filtered = STATE.logAgentFilter === "all"
    ? allDecs.slice()
    : allDecs.filter(d => d.agent_seat === STATE.logAgentFilter);

  if (!STATE.logChronological) {
    filtered.reverse();
  }

  const streamEl = document.getElementById("decision-stream");
  if (!filtered.length) {
    streamEl.innerHTML = `<div style="color:var(--muted); padding:20px 6px;">No messages in this thread filter yet.</div>`;
    return;
  }

  let htmlParts = [];
  let prevDayKey = null;

  for (let i = 0; i < filtered.length; i++) {
    const d = filtered[i];
    const dayKey = formatLocalDateKey(d.timestamp);
    const nextDayKey = i + 1 < filtered.length ? formatLocalDateKey(filtered[i + 1].timestamp) : null;
    const isLastInDay = nextDayKey !== dayKey;

    if (dayKey !== prevDayKey) {
      htmlParts.push(`
        <div class="chat-day-divider">
          <span class="chat-day-line"></span>
          <span class="chat-day-pill">${formatChatDay(d.timestamp)}</span>
          <span class="chat-day-line"></span>
        </div>
      `);
      prevDayKey = dayKey;
    }

    const meta = SEAT_META[d.agent_seat] || SEAT_META["cio-orchestrator"];
    const isVetoOrHalt = d.action_type.includes("VETO") || d.action_type.includes("HALT") || d.action_type.includes("FLATTEN");
    const isPassOrApprove = !isVetoOrHalt && (d.action_type.includes("PASS") || d.action_type.includes("APPROVE") || d.action_type === "RISK_SIZE");

    const seatColor = isVetoOrHalt ? "#fb7185" : meta.color;
    const seatSoft = isVetoOrHalt ? "rgba(251, 113, 133, 0.18)" : meta.soft;
    const seatBorder = isVetoOrHalt ? "rgba(251, 113, 133, 0.45)" : meta.border;
    const avatarSvg = (isVetoOrHalt && meta.vetoIcon) ? meta.vetoIcon : meta.icon;
    const bubbleMod = isVetoOrHalt ? "is-veto" : (isPassOrApprove ? "is-pass" : "");
    const actionCls = isVetoOrHalt ? "bad" : (isPassOrApprove ? "safe" : meta.pill);

    const footerChips = [];
    if (d.strategy_id) {
      footerChips.push(`<span class="chat-reaction-pill">#${d.strategy_id}</span>`);
    }
    if (d.trial_id != null) {
      footerChips.push(`<button class="chat-reaction-pill interactive" onclick="jumpToTrialFromLog(${d.trial_id})">Inspect Trial #${d.trial_id} &nearr;</button>`);
    }
    const footerHtml = footerChips.length
      ? `<div class="chat-footer-chips">${footerChips.join("")}</div>`
      : "";

    htmlParts.push(`
      <article class="chat-row ${isLastInDay ? 'last-in-group' : ''}"
               style="--seat-color:${seatColor}; --seat-soft:${seatSoft}; --seat-border:${seatBorder};">
        <div class="chat-rail">
          <div class="chat-avatar term" data-term="${meta.term}">
            ${avatarSvg}
            <span class="chat-avatar-status ${isVetoOrHalt ? 'veto' : ''}"></span>
          </div>
          <div class="chat-spine"></div>
        </div>
        <div class="chat-main">
          <div class="chat-sender-bar">
            <span class="chat-sender-name term" data-term="${meta.term}">${meta.name}</span>
            <span class="chat-role-badge">${meta.role}</span>
            <span class="chat-handle">@${d.agent_seat}</span>
            <span class="chat-time" title="${d.timestamp}">${formatChatTime(d.timestamp)}</span>
            <span class="chat-seq">#${d.decision_id}</span>
          </div>
          <div class="chat-bubble ${bubbleMod}">
            <div class="chat-oneliner">
              <span class="chat-action-tag ${actionCls}">${d.action_type}</span>
              <span>${enrichTextWithTooltips(d.oneliner)}</span>
            </div>
            <p class="chat-reasoning">${enrichTextWithTooltips(d.reasoning)}</p>
            ${footerHtml}
          </div>
        </div>
      </article>
    `);
  }

  streamEl.innerHTML = htmlParts.join("");
}

async function refreshAll(isBackgroundPoll = false) {
  const res = await fetch("/api/overview");
  if (!res.ok) return;
  const ov = await res.json();
  STATE.overview = ov;

  const isPublicDemo = window.location.search.includes("demo=1");
  document.getElementById("fund-name").textContent = isPublicDemo ? "QUANT MICRO-FUND COCKPIT" : ov.fund_name;
  document.getElementById("mode-pill").textContent = "EXECUTION: " + ov.execution_mode;
  const alp = document.getElementById("alpaca-pill");
  alp.textContent = ov.alpaca_paper_configured ? "ALPACA PAPER: READY" : "ALPACA: OFFLINE FIXTURE";
  alp.className = "pill term " + (ov.alpaca_paper_configured ? "safe" : "warn");
  document.getElementById("trials-pill").textContent = "TRIALS N = " + ov.trial_count;

  if (ov.auto_tick && ov.auto_tick.enabled) {
    STATE.nextTickCountdown = ov.auto_tick.next_tick_in_seconds;
    updateAutoTickBadge();
    const pill = document.getElementById("autotick-pill");
    if (pill) { pill.className = "pill info term"; }
  } else {
    STATE.nextTickCountdown = null;
    document.getElementById("autotick-label").textContent = "AUTO-SOAK: PAUSED";
    const pill = document.getElementById("autotick-pill");
    if (pill) { pill.className = "pill warn term"; }
  }

  const gateTermMap = {
    GATE_0_RFC: "gate_0",
    GATE_1_BACKTEST: "gate_1",
    GATE_2_RISK_APPROVED: "gate_2",
    GATE_3_SIM_SOAK: "gate_3",
    GATE_4_LIVE: "gate_4"
  };
  const gatesOrder = Object.keys(gateTermMap);

  document.getElementById("gate-cards").innerHTML = ov.strategies.map(s => `
    <div class="strategy-item">
      <div style="display:flex; justify-content:space-between; align-items:center; gap:10px;">
        <strong>${s.name} (<code>${s.strategy_id}</code>)</strong>
        <span class="pill">${s.rfc_id}</span>
      </div>
      <div class="card-subtitle">${enrichTextWithTooltips(s.description)}</div>
      <div class="gate-bar">
        ${gatesOrder.map(g => `<span class="gate-step term ${s.current_gate === g ? 'current' : ''}" data-term="${gateTermMap[g]}">${g.replace('GATE_','G')}</span>`).join("")}
      </div>
    </div>
  `).join("");

  document.getElementById("trials-tbody").innerHTML = ov.trials.map(t => `
    <tr class="clickable ${Number(t.trial_id) === Number(STATE.selectedTrialId) ? 'selected-row' : ''}" data-tid="${t.trial_id}" onclick="selectTrial(${t.trial_id})">
      <td class="num">#${t.trial_id}</td>
      <td><code>${t.strategy_id}</code></td>
      <td class="num">${t.timeframe}</td>
      <td><span class="term" data-term="data_source">${t.data_source}</span></td>
      <td class="num">${spct(t.cagr)}</td>
      <td class="num">${t.sharpe_annual.toFixed(2)}</td>
      <td class="num">${t.sharpe_t_stat.toFixed(2)}</td>
      <td class="num">${t.expected_max_sr.toFixed(2)}</td>
      <td class="num">${pct(t.deflated_sharpe)}</td>
      <td class="num">${spct(t.alpha_annual)}</td>
      <td class="num">${t.beta_mkt.toFixed(2)}</td>
      <td class="num">${pct(t.max_drawdown)}</td>
      <td class="num">${usd(t.total_shortfall_usd)}</td>
      <td><span class="pill term ${t.audit_verdict === 'PASS' ? 'safe' : 'bad'}" data-term="audit_verdict">${t.audit_verdict || "—"}</span></td>
    </tr>
  `).join("");

  const navTsHdr = document.getElementById("nav-ts-header");
  if (navTsHdr) navTsHdr.textContent = `Timestamp (${getBrowserTzShort()})`;

  document.getElementById("nav-tbody").innerHTML = ov.nav.slice().reverse().slice(0, 15).map(n => `
    <tr>
      <td class="num" title="${n.timestamp}">${formatLocalDateTime(n.timestamp)}</td>
      <td><code>${n.strategy_id}</code></td>
      <td><span class="term" data-term="paper_live">${n.mode}</span></td>
      <td class="num">${usd(n.equity)}</td>
      <td class="num">${pct(n.gross_exposure)}</td>
      <td class="num">${pct(n.garch_annual_vol)}</td>
      <td class="num">${usd(n.es_95_usd)}</td>
    </tr>
  `).join("");

  document.getElementById("fills-tbody").innerHTML = ov.fills.slice(0, 20).map(f => `
    <tr>
      <td class="num" title="${f.timestamp}">${formatLocalDateTime(f.timestamp)}</td>
      <td><strong>${f.symbol}</strong></td>
      <td>${f.side.toUpperCase()}</td>
      <td class="num">${f.qty.toFixed(2)}</td>
      <td class="num">${usd(f.decision_mid)}</td>
      <td class="num">${usd(f.fill_price)}</td>
      <td class="num">${f.spread_bps.toFixed(1)} bps</td>
      <td class="num">${f.impact_bps.toFixed(1)} bps</td>
      <td class="num">${usd(f.shortfall_usd)}</td>
    </tr>
  `).join("");

  document.getElementById("souls-tbody").innerHTML = ov.souls.map(s => `
    <tr>
      <td><strong><code>${s.seat}</code></strong><br/><span class="card-subtitle">${s.title}</span></td>
      <td><span class="pill info">${s.provider_label || "Local Antigravity CLI"}</span></td>
      <td><span class="pill">${s.model}</span></td>
      <td class="num">${s.effort}</td>
      <td>${enrichTextWithTooltips(s.summary)}</td>
    </tr>
  `).join("");

  if (ov.settings) {
    STATE.settings = ov.settings;
    if (!STATE.settingsRendered || !STATE.settingsDirty) {
      renderSetupTab();
    } else {
      updateRuntimeStatusPill();
    }
  }

  if (!isBackgroundPoll) {
    renderGlossary();
    renderDecisionLog();
    if (STATE.selectedTrialId == null && ov.trials.length) {
      // Default to first trial that actually traded if available, otherwise newest trial
      const activeTrial = ov.trials.find(t => t.n_trades > 0 && t.data_source.startsWith("alpaca")) || ov.trials[0];
      await selectTrial(activeTrial.trial_id, false);
    } else {
      renderKpiStrip();
    }
  } else {
    renderDecisionLog();
    renderKpiStrip();
  }
}

function updateAutoTickBadge() {
  const ov = STATE.overview;
  if (!ov || !ov.auto_tick || !ov.auto_tick.enabled) return;
  const s = STATE.nextTickCountdown != null ? STATE.nextTickCountdown : ov.auto_tick.interval_seconds;
  document.getElementById("autotick-label").textContent =
    `AUTO-SOAK (${ov.auto_tick.interval_seconds}s) · Next in ${Math.max(0, s)}s`;
}

/* =========================================================================
   5. TAB 4: AUTOMATION CONTROLS, LOCAL CLI / CLOUD API & AGENT ROUTING
   ========================================================================= */
function markSettingsDirty() {
  STATE.settingsDirty = true;
}

function updateAiNextRunPill() {
  const el = document.getElementById("cfg-ai-next-run");
  if (!el) return;
  const masterEl = document.getElementById("cfg-master-enabled");
  const aiEl = document.getElementById("cfg-ai-enabled");
  const cadEl = document.getElementById("cfg-ai-cadence");
  const masterOn = masterEl ? masterEl.checked : false;
  const aiOn = aiEl ? aiEl.checked : false;
  const uiCadence = cadEl ? cadEl.value : "weekly";

  if (uiCadence === "manual") {
    el.className = "pill";
    el.textContent = "MANUAL ONLY · Triggered on demand";
    return;
  }

  const sched = STATE.settings && STATE.settings.orchestrator_schedule;
  const matchesSaved = sched && sched.cadence === uiCadence;
  const countdownS = matchesSaved
    ? (STATE.nextAiRunCountdown != null ? STATE.nextAiRunCountdown : sched.next_run_in_seconds)
    : null;
  const localSlot = (matchesSaved && sched.next_run_at) ? formatLocalDateTime(sched.next_run_at) : "";

  if (!matchesSaved) {
    const slotText = uiCadence === "daily" ? "Mon–Fri 16:15 ET" : "Fridays 16:30 ET";
    el.className = "pill info";
    el.textContent = `Schedule: ${slotText} · Click Save to arm countdown`;
    return;
  }

  const hm = formatCountdownHm(countdownS);
  if (masterOn && aiOn) {
    el.className = "pill safe";
    el.textContent = `Next run in ${hm} · ${localSlot}`;
  } else {
    el.className = "pill warn";
    el.textContent = `PAUSED · Next slot in ${hm} (${localSlot})`;
  }
}

function updateOrchestratorRunStatus() {
  const lastEl = document.getElementById("cfg-ai-last-run");
  const btnEl = document.getElementById("btn-run-sprint-now");
  if (!lastEl || !STATE.overview) return;
  const orch = STATE.overview.orchestrator || {};
  if (orch.running) {
    lastEl.style.color = "var(--accent)";
    lastEl.textContent = "R&D sprint running now — watch live decisions stream into Chat...";
    if (btnEl) {
      btnEl.disabled = true;
      btnEl.textContent = "Running Sprint...";
    }
  } else {
    if (btnEl) {
      btnEl.disabled = false;
      btnEl.textContent = "Run Sprint Now";
    }
    if (orch.last_error) {
      lastEl.style.color = "var(--red)";
      lastEl.textContent = `Last sprint error (${formatLocalDateTime(orch.last_run_at)}): ${orch.last_error}`;
    } else if (orch.last_run_at) {
      lastEl.style.color = "#86efac";
      lastEl.textContent = `Last run (${formatLocalDateTime(orch.last_run_at)}): ${orch.last_summary || "Completed"}`;
    } else {
      lastEl.style.color = "var(--muted)";
      lastEl.textContent = "Ready · Armed for scheduled slot or on-demand test";
    }
  }
}

async function runSprintNow() {
  const btnEl = document.getElementById("btn-run-sprint-now");
  const lastEl = document.getElementById("cfg-ai-last-run");
  if (btnEl) {
    btnEl.disabled = true;
    btnEl.textContent = "Starting...";
  }
  const res = await fetch("/api/orchestrator/run", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ sync_data: true })
  });
  const data = await res.json();
  if (lastEl) {
    lastEl.style.color = data.started ? "var(--accent)" : "var(--amber)";
    lastEl.textContent = data.message || "Triggered.";
  }
  if (data.started) {
    // Poll faster every 3s while sprint executes so user sees live updates in Chat & Desk
    const fastPoll = setInterval(async () => {
      await refreshAll(true);
      if (!STATE.overview || !STATE.overview.orchestrator || !STATE.overview.orchestrator.running) {
        clearInterval(fastPoll);
      }
    }, 3000);
  }
}

function updateRuntimeStatusPill() {
  const el = document.getElementById("cfg-soak-runtime-status");
  if (el && STATE.overview) {
    const at = STATE.overview.auto_tick || {};
    if (at.enabled) {
      el.className = "pill safe";
      el.textContent = `RUNNING · ${at.interval_seconds}s · Ticks: ${at.tick_count || 0}`;
    } else {
      el.className = "pill warn";
      el.textContent = `PAUSED · Ticks: ${at.tick_count || 0}`;
    }
  }
  updateAiNextRunPill();
  updateOrchestratorRunStatus();
}

function onAutomationControlChange() {
  STATE.settingsDirty = true;
  const master = document.getElementById("cfg-master-enabled").checked;
  const soak = document.getElementById("cfg-soak-enabled").checked;
  const ai = document.getElementById("cfg-ai-enabled").checked;

  document.getElementById("cfg-master-label").textContent = master ? "ON" : "OFF";
  document.getElementById("cfg-soak-label").textContent = (master && soak) ? "ON" : "PAUSED";
  document.getElementById("cfg-ai-label").textContent = (master && ai) ? "ON" : "OFF";

  const banner = document.getElementById("master-auto-banner");
  if (banner) banner.classList.toggle("is-paused", !master);
  updateAiNextRunPill();
}

function renderSetupTab() {
  const st = STATE.settings;
  if (!st) return;
  STATE.settingsRendered = true;

  // 1. Automation switches
  const auto = st.automation || {};
  const sched = st.orchestrator_schedule || {};
  STATE.nextAiRunCountdown = sched.next_run_in_seconds != null ? Number(sched.next_run_in_seconds) : null;
  document.getElementById("cfg-master-enabled").checked = !!auto.master_enabled;
  document.getElementById("cfg-soak-enabled").checked = !!auto.auto_soak_enabled;
  document.getElementById("cfg-tick-seconds").value = auto.auto_soak_tick_seconds || 60;
  document.getElementById("cfg-ai-enabled").checked = !!auto.ai_orchestrator_enabled;
  document.getElementById("cfg-ai-cadence").value = auto.ai_rd_cadence || "weekly";
  document.getElementById("cfg-max-trials").value = auto.max_trials_per_sprint || 3;
  document.getElementById("cfg-weekly-retro").checked = !!auto.ai_weekly_retro_enabled;
  onAutomationControlChange();
  STATE.settingsDirty = false;
  updateRuntimeStatusPill();

  // 2. Local CLI & Cloud API provider cards
  const providers = st.providers || {};
  const localIds = ["antigravity_cli", "claude_code_cli"];
  const cloudIds = ["gemini_api", "claude_api", "openai_api"];

  document.getElementById("local-cli-grid").innerHTML = localIds.map(pid => {
    const p = providers[pid];
    if (!p) return "";
    const pillCls = p.ready ? "safe" : "warn";
    return `
      <div class="provider-card ${p.ready ? 'is-ready' : ''}">
        <div class="sub-panel-head">
          <div>
            <strong>${p.label}</strong>
            <div class="card-subtitle">${p.description}</div>
          </div>
          <span class="pill ${pillCls}">${p.status_label}</span>
        </div>
        <div class="field-group">
          <label for="cli-path-${pid}">Executable Path Override (Optional — Auto-Detected if Blank)</label>
          <input type="text" id="cli-path-${pid}" class="ui-input mono"
                 placeholder="${pid === 'antigravity_cli' ? 'agy (auto-detected from PATH)' : 'claude (auto-detected from PATH)'}"
                 value="${(p.cli_path || '').replace(/"/g, '&quot;')}" oninput="markSettingsDirty()" />
        </div>
        <div style="font-family:var(--mono); font-size:11.5px; color:var(--muted);">
          Resolved: ${p.resolved_path ? p.resolved_path : "Not found on PATH yet"}
        </div>
        <div style="display:flex; align-items:center; justify-content:space-between; gap:8px; flex-wrap:wrap;">
          <label class="toggle-switch">
            <input type="checkbox" id="prov-en-${pid}" ${p.enabled ? "checked" : ""} onchange="saveSingleProvider('${pid}')" />
            <span class="toggle-track"></span>
            <span class="toggle-label">${p.enabled ? "ENABLED" : "DISABLED"}</span>
          </label>
          <div style="display:flex; gap:8px;">
            <button class="ctrl-btn" onclick="saveSingleProvider('${pid}')">Save Path</button>
            <button class="ctrl-btn active" onclick="probeProvider('${pid}')">Test CLI</button>
          </div>
        </div>
        <div class="provider-probe-out" id="probe-${pid}"></div>
      </div>
    `;
  }).join("");

  document.getElementById("cloud-api-grid").innerHTML = cloudIds.map(pid => {
    const p = providers[pid];
    if (!p) return "";
    const pillCls = p.ready ? "safe" : "warn";
    return `
      <div class="provider-card ${p.ready ? 'is-ready' : ''}">
        <div class="sub-panel-head">
          <div>
            <strong>${p.label}</strong>
            <div class="card-subtitle">${p.description}</div>
          </div>
          <span class="pill ${pillCls}">${p.status_label}</span>
        </div>
        <div class="field-group">
          <label for="api-key-${pid}">${p.env_key} (Saved to git-ignored .env)</label>
          <input type="password" id="api-key-${pid}" class="ui-input mono"
                 placeholder="${p.api_key_configured ? 'Saved (' + p.api_key_hint + ') — enter new key to replace' : 'Paste ' + p.env_key + '...'}"
                 autocomplete="off" oninput="markSettingsDirty()" />
        </div>
        <div style="display:flex; align-items:center; justify-content:space-between; gap:8px; flex-wrap:wrap;">
          <label class="toggle-switch">
            <input type="checkbox" id="prov-en-${pid}" ${p.enabled ? "checked" : ""} onchange="saveSingleProvider('${pid}')" />
            <span class="toggle-track"></span>
            <span class="toggle-label">${p.enabled ? "ENABLED" : "DISABLED"}</span>
          </label>
          <div style="display:flex; gap:6px; flex-wrap:wrap;">
            <button class="ctrl-btn" onclick="saveSingleProvider('${pid}')">Save Key</button>
            ${p.api_key_configured ? `<button class="ctrl-btn" onclick="clearProviderKey('${pid}')">Clear</button>` : ""}
            <button class="ctrl-btn active" onclick="probeProvider('${pid}')">Test API</button>
          </div>
        </div>
        <div class="provider-probe-out" id="probe-${pid}"></div>
      </div>
    `;
  }).join("");

  // 3. Per-Agent Model Routing Table
  renderAgentRoutingTable();
}

function renderAgentRoutingTable() {
  const st = STATE.settings;
  if (!st) return;
  const providers = st.providers || {};
  const agents = st.agents || {};
  const seats = st.seats || [];
  const efforts = st.effort_levels || ["Low", "Medium", "High"];
  const providerOrder = ["antigravity_cli", "claude_code_cli", "gemini_api", "claude_api", "openai_api"];

  document.getElementById("agent-routing-tbody").innerHTML = seats.map(s => {
    const seat = s.seat;
    const cfg = agents[seat] || { provider: "antigravity_cli", model: "Gemini 4 Carbon", effort: "High" };
    const meta = SEAT_META[seat] || SEAT_META["cio-orchestrator"];
    const pSpec = providers[cfg.provider] || providers["antigravity_cli"];
    const models = (pSpec && pSpec.models) ? pSpec.models : [cfg.model];
    const dlId = `models-dl-${seat}`;

    const providerOpts = providerOrder.map(pid => {
      const p = providers[pid];
      if (!p) return "";
      return `<option value="${pid}" ${cfg.provider === pid ? "selected" : ""}>${p.label}</option>`;
    }).join("");

    const effortOpts = efforts.map(ef =>
      `<option value="${ef}" ${cfg.effort === ef ? "selected" : ""}>${ef}</option>`
    ).join("");

    const modelDatalistOpts = models.map(m => `<option value="${m}"></option>`).join("");

    return `
      <tr>
        <td>
          <div style="display:flex; align-items:center; gap:9px;">
            <span class="persona-chip-dot" style="--seat-color:${meta.color}; width:10px; height:10px;"></span>
            <div>
              <strong>${meta.name}</strong>
              <div class="card-subtitle"><code>${seat}</code></div>
            </div>
          </div>
        </td>
        <td>
          <select id="ag-prov-${seat}" class="ui-select" onchange="onAgentProviderChange('${seat}')">
            ${providerOpts}
          </select>
        </td>
        <td>
          <input type="text" id="ag-model-${seat}" list="${dlId}" class="ui-input mono"
                 value="${(cfg.model || '').replace(/"/g, '&quot;')}" oninput="markSettingsDirty()" />
          <datalist id="${dlId}">${modelDatalistOpts}</datalist>
        </td>
        <td>
          <select id="ag-effort-${seat}" class="ui-select mono" onchange="markSettingsDirty()">
            ${effortOpts}
          </select>
        </td>
      </tr>
    `;
  }).join("");
}

function onAgentProviderChange(seat) {
  STATE.settingsDirty = true;
  const st = STATE.settings;
  if (!st) return;
  const newProv = document.getElementById(`ag-prov-${seat}`).value;
  const preset = (st.presets && st.presets[newProv] && st.presets[newProv][seat]) || null;
  const pSpec = st.providers && st.providers[newProv];
  const models = (pSpec && pSpec.models) ? pSpec.models : [];

  const dl = document.getElementById(`models-dl-${seat}`);
  if (dl) dl.innerHTML = models.map(m => `<option value="${m}"></option>`).join("");
  if (preset) {
    document.getElementById(`ag-model-${seat}`).value = preset.model;
    document.getElementById(`ag-effort-${seat}`).value = preset.effort;
  } else if (models.length) {
    document.getElementById(`ag-model-${seat}`).value = models[0];
  }
}

function applyAgentPreset(presetKey) {
  const st = STATE.settings;
  if (!st || !st.presets || !st.presets[presetKey]) return;
  const preset = st.presets[presetKey];
  STATE.settings.agents = JSON.parse(JSON.stringify(preset));
  renderAgentRoutingTable();
  STATE.settingsDirty = true;
  document.getElementById("agent-save-status").textContent =
    `Loaded '${presetKey}' curated defaults — click "Save Per-Agent Model Definitions" to persist.`;
}

async function postSettingsUpdate(payload, statusElId, successMsg) {
  const statusEl = statusElId ? document.getElementById(statusElId) : null;
  if (statusEl) statusEl.textContent = "Saving...";
  const res = await fetch("/api/settings", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  });
  if (!res.ok) {
    if (statusEl) statusEl.textContent = "Error saving settings.";
    return;
  }
  const data = await res.json();
  STATE.settings = data.settings;
  STATE.settingsDirty = false;
  if (STATE.overview) {
    STATE.overview.auto_tick = data.auto_tick;
    STATE.overview.souls = data.souls;
    STATE.overview.settings = data.settings;
  }
  renderSetupTab();
  await refreshAll(true);
  if (statusEl) statusEl.textContent = successMsg;
}

async function saveAutomationSettings() {
  const payload = {
    automation: {
      master_enabled: document.getElementById("cfg-master-enabled").checked,
      auto_soak_enabled: document.getElementById("cfg-soak-enabled").checked,
      auto_soak_tick_seconds: Number(document.getElementById("cfg-tick-seconds").value || 60),
      ai_orchestrator_enabled: document.getElementById("cfg-ai-enabled").checked,
      ai_rd_cadence: document.getElementById("cfg-ai-cadence").value,
      max_trials_per_sprint: Number(document.getElementById("cfg-max-trials").value || 3),
      ai_weekly_retro_enabled: document.getElementById("cfg-weekly-retro").checked
    }
  };
  await postSettingsUpdate(payload, "auto-save-status", "Saved & applied live to background scheduler.");
}

async function saveSingleProvider(pid) {
  const enEl = document.getElementById(`prov-en-${pid}`);
  const pathEl = document.getElementById(`cli-path-${pid}`);
  const keyEl = document.getElementById(`api-key-${pid}`);
  const pObj = { enabled: enEl ? enEl.checked : false };
  if (pathEl) pObj.cli_path = pathEl.value.trim();
  if (keyEl && keyEl.value.trim()) pObj.api_key = keyEl.value.trim();
  await postSettingsUpdate({ providers: { [pid]: pObj } }, null, "");
  const out = document.getElementById(`probe-${pid}`);
  if (out) {
    out.className = "provider-probe-out show ok";
    out.textContent = keyEl && keyEl.value.trim()
      ? "API key saved securely to git-ignored .env (masked on screen)."
      : "Provider settings saved.";
  }
}

async function clearProviderKey(pid) {
  await postSettingsUpdate({ providers: { [pid]: { clear_api_key: true, enabled: false } } }, null, "");
  const out = document.getElementById(`probe-${pid}`);
  if (out) {
    out.className = "provider-probe-out show";
    out.textContent = "API key cleared from local .env.";
  }
}

async function probeProvider(pid) {
  const out = document.getElementById(`probe-${pid}`);
  if (out) {
    out.className = "provider-probe-out show";
    out.textContent = "Probing connection...";
  }
  const res = await fetch("/api/providers/test", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ provider_id: pid })
  });
  const data = await res.json();
  if (out) {
    out.className = "provider-probe-out show " + (data.ok ? "ok" : "err");
    out.textContent = (data.ok ? "OK: " : "CHECK: ") + (data.detail || "Done");
  }
}

async function saveAgentRouting() {
  const seats = (STATE.settings && STATE.settings.seats) || [];
  const agents = {};
  seats.forEach(s => {
    const seat = s.seat;
    agents[seat] = {
      provider: document.getElementById(`ag-prov-${seat}`).value,
      model: document.getElementById(`ag-model-${seat}`).value.trim(),
      effort: document.getElementById(`ag-effort-${seat}`).value
    };
  });
  await postSettingsUpdate({ agents }, "agent-save-status", "Saved per-agent model & effort definitions across all 7 SOULs.");
}

// 1-second local countdown + silent background telemetry sync every 15s
setInterval(() => {
  if (STATE.nextTickCountdown != null && STATE.nextTickCountdown > 0) {
    STATE.nextTickCountdown -= 1;
    updateAutoTickBadge();
  }
  if (STATE.nextAiRunCountdown != null && STATE.nextAiRunCountdown > 0) {
    STATE.nextAiRunCountdown -= 1;
    updateAiNextRunPill();
  }
}, 1000);

setInterval(() => {
  refreshAll(true);
}, 15000);

refreshAll(false);
</script>
</body>
</html>
"""
