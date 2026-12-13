```text
Micro-Fund Working Group                Systems Architect & Quant Educator
Request for Comments: MF-RFC-0203                     Quant Micro-Fund
Category: Standards Track                                  December 2026
Status: Active (v1.6 Unified Desk, Slack-Style Chat, Live Plane 2 R&D Orchestrator)
```

# CLI Operations and Local Web Cockpit Specification

## Abstract

This memo specifies the human and AI-agent operational interfaces for the micro-fund platform: the deterministic command-line interface (`fund.cli`) and the local Web Cockpit (`fund.cockpit`) `[MF-RFC-0200]`. Version 1.1 consolidates operational, research, risk, and execution views into a single spacious high-contrast **Fund Desk** screen (paired with a **Quant Academy & Desk SOULs** screen), mandates hover tooltips on every technical term, provides dedicated `?` Help modals on every screen and box, renders interactive zoom/pan charts with hover crosshairs, and replaces manual web run buttons with an automatic background paper-soak tick daemon.

## Status of This Memo

This memo is an active Standards Track specification for operator UX and automated CLI orchestration.

## Copyright Notice

Copyright (c) 2026 Quant Micro-Fund Principal. Internal engineering specification.

## Table of Contents

1. [Introduction](#1-introduction)
   1.1. [Requirements Language](#11-requirements-language)
2. [Deterministic CLI Commands (`fund.cli`)](#2-deterministic-cli-commands-fundcli)
3. [Local Web Cockpit Architecture (`fund.cockpit`)](#3-local-web-cockpit-architecture-fundcockpit)
4. [Universal Tooltips, Help Modals, and Interactive Charts](#4-universal-tooltips-help-modals-and-interactive-charts)
5. [Automatic Background Paper-Soak Scheduler](#5-automatic-background-paper-soak-scheduler)
6. [Security and Capital Risk Considerations](#6-security-and-capital-risk-considerations)
7. [References](#7-references)
   7.1. [Normative References](#71-normative-references)
   7.2. [Informative References](#72-informative-references)
8. [Authors' Addresses](#8-authors-addresses)

---

## 1. Introduction

Because our micro-fund pairs autonomous AI Desk Agents with a human Principal who is learning quantitative trading while governing capital, the Web Cockpit MUST never present unexplained jargon, static dead charts, or disconnected multi-tab selection loops. Every screen, box, chart, and technical word MUST teach clearly on demand while staying spacious, minimalist, and high-contrast.

### 1.1. Requirements Language

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in BCP 14 `[RFC2119]` `[RFC8174]`.

---

## 2. Deterministic CLI Commands (`fund.cli`)

The CLI exposes the deterministic lifecycle commands:
- `fund status`: Prints desk overview, market store inventory, Alpaca credential readiness, total logged trials $N$, strategy gate states, and latest NAV/risk snapshot.
- `fund data sync [--source alpaca|fixture] [--symbols ...] [--timeframe 1d|1h|15m]`: Populates or updates the point-in-time `MarketStore`.
- `fund backtest <strategy_id|all> [--timeframe 1d|1h|15m] [--capital 100000]`: Executes purged walk-forward validation, logs trial $N$, runs factor attribution, and records `RiskAuditor` Gate 2 checks.
- `fund audit <trial_id>`: Runs `RiskAuditor` producing a `PASS` or `VETO` breakdown.
- `fund soak step [--mode paper_live|alpaca_paper] [--strategy <id|all>]`: Executes one deterministic forward simulation tick.
- `fund retro [--output ...]`: Generates an `[MF-RFC-0001]`-compliant normalized retrospective report.
- `fund explain <trial_id>`: Prints a `quant-educator` worked-arithmetic walkthrough.
- `fund log [--agent <seat>] [--limit 50]`: Prints the chronological `agent_decisions` stream (one-liner + one-paragraph reasoning).
- `fund flatten-all [--mode paper_live|alpaca_paper|alpaca_live]`: Emergency circuit-breaker flatten.
- `fund cockpit [--host 0.0.0.0] [--port 8765] [--tick-seconds 60]`: Starts the local Web Cockpit server (LAN-accessible by default; pass `--host 127.0.0.1` on untrusted networks) and background paper-soak scheduler.

---

## 3. Local Web Cockpit Architecture (`fund.cockpit`)

`fund.cockpit` runs a zero-dependency local HTTP + JSON API server (`/api/overview`, `/api/trials`, `/api/trials/<id>`, `/api/decisions`, `/api/souls`, `/api/settings`, `/api/providers/test`, `/api/orchestrator/run`) serving a high-contrast dark obsidian single-page interface (`#030509` canvas, `#090e18` cards, crisp `#f8fafc` typography, generous spacing) structured into **four tabs**:

1. **Tab 1 — `Fund Desk` (Unified Single-Screen Command & Research View)**:
   - **Selected Trial & Live Soak KPI Strip**: Dynamically updates to reflect the currently selected trial alongside live Gate 3 paper-soak equity.
   - **Interactive Charts Pair**:
     1. *Out-of-Sample Equity & Friction Chart* (Net Equity, Gross Pre-Friction Equity, and normalized `SPY` Benchmark).
     2. *Underwater Drawdown & Circuit-Breaker Chart* (Running peak-to-trough drawdown `%` against the `-12%` circuit-breaker ceiling).
   - **Research Trial Selector (`1..N`)**: Selecting any trial row updates the KPIs, interactive charts, Risk Sentinel audit breakdown, and Academy worked-math cards in place without changing tabs.
   - **Risk Sentinel Gate 2 Red-Team Audit & 5-Gate Strategy Pipeline**: Side-by-side/stacked visibility into every check (`PASS`/`VETO`) and each strategy's current Gate (`Gate 0`–`Gate 4`).
   - **Gate 3 Paper-Soak NAV & Implementation Shortfall Blotter**: Live telemetry fed automatically by the background soak scheduler.
2. **Tab 2 — `Fund Log` (Slack-Inspired Multi-Agent Chat Thread)**:
   - Renders every decision made by every Desk Agent in sequence (`agent_decisions` `[MF-RFC-0201, Section 3]`) as an interactive **Slack-style workspace channel & thread** (`#fund-desk-decisions`), filterable via clickable persona chips/avatars and order (`Chronological` vs. `Newest First`), with calendar-day dividers between sessions.
   - **Persona Avatar & Chat Bubble Layout**:
     - **Left Rail**: Circular persona icon (`42px` avatar with bespoke SVG glyph, persona accent ring, and status dot) joined along a vertical thread spine.
     - **Sender Header**: Human-readable persona title, role badge (`CIO`, `ALPHA`, `CRO`, `EXEC`, `PERF`, `EDU`, `SYS`), `@seat` handle, UTC time, and sequence `#id`.
     - **Speech Bubble** (`4px 16px 16px 16px` chat bubble, rose-accented on `VETO`/`HALT`) housing the **Strict Two-Part Entry**:
       1. **Data-Complete One-Liner**: Monospace attachment strip inside the bubble with action badge and all critical quantitative metrics (tickers, weights, trial `#`, Sharpe/t-stat/DSR/Alpha/MaxDD, fill price/spread/impact/shortfall, or gate transition).
       2. **Single-Paragraph Reasoning**: Conversational chat prose expanding strictly on *why* the agent reached that decision, followed by compact Slack-style context pills (`#strategy_id` and `Inspect Trial #X ↗`).
3. **Tab 3 — `Quant Academy & Desk SOULs`**:
   - Live `quant-educator` worked-arithmetic walkthrough cards synced to the selected trial, an interactive searchable Quantitative Glossary, and the 7 Micro-Fund SOUL governance cards dynamically reflecting each agent's configured provider, model, and effort.
4. **Tab 4 — `Automation & AI Setup`**:
   - **Automation Master & Subsystem Switches**: Live ON/OFF toggles and interval/cadence controls for:
     1. *Deterministic Paper-Soak Auto-Tick Daemon* (live start/pause + `tick_seconds` interval).
     2. *Autonomous AI Desk Orchestrator* (enable/disable scheduled R&D sprints, cadence `manual` / `daily` [`Mon–Fri 16:15 ET` post-close] / `weekly` [`Fri 16:30 ET` post-close], live `Next run in Xh Ym` countdown in the same box, weekly Friday retro toggle, and `max_trials_per_sprint` budget to prevent `TRIALS N` inflation).
   - **Browser-Local Timezone Rendering**: All UI timestamps across Tabs 1–4 MUST render in the browser's local timezone and daylight saving offset by default (retaining canonical ISO-8601 UTC in SQLite storage and hover `title` attributes).
   - **Responsive Phone Layout (`<= 680px`)**: Viewports from `375px` through `680px` MUST switch to a single-column phone layout (single-row 4-icon tab bar without words; desktop shows icon + short labels `Desk`, `Chat`, `Learn`, `Setup`; stacked cards/panels, wrapped one-liners inside chat bubbles, full-width form controls, stacked per-agent routing rows, and zero horizontal page overflow), while leaving layouts `> 680px` unchanged.
   - **Local CLI & Cloud AI Providers**:
     - *Local CLI Runtimes*: Auto-detection, custom binary path override, and live `--version` probe for **Local Antigravity CLI (`agy`)** and **Claude Code CLI (`claude`)**.
     - *Direct Cloud AI APIs*: Secure masked credential management (`GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`) persisted strictly to git-ignored `.env` (never returned in plaintext by HTTP GET, never written to tracked files).
   - **Per-Agent Model & Effort Definitions**:
     - Configures `provider`, `model`, and `effort` (`Low` / `Medium` / `High`) for each of the 7 SOULs (`cio-orchestrator` through `quant-educator`), with 1-click curated desk presets for **Gemini 4**, **Anthropic Claude** (`claude-opus-4-6` / `claude-sonnet-4-6` / `claude-haiku-4-5`), **OpenAI** (`gpt-5.4` / `o3` / `gpt-5.4-mini`), **Local Antigravity CLI**, and **Claude Code CLI**. Non-secret desk preferences persist strictly to git-ignored `data/desk_settings.json`.

---

## 4. Universal Tooltips, Help Modals, and Interactive Charts

1. **Every Technical Term Has a Tooltip**: Every quantitative or operational term (`Sharpe`, `t-Stat`, `Luck SR0`, `DSR`, `CAGR`, `FF Alpha`, `Beta MKT`, `VaR_95`, `ES_95`, `MaxDD`, `GARCH Vol`, `Spread bps`, `Sqrt Impact`, `Implementation Shortfall`, `Gate 0..4`, `PASS`/`VETO`, etc.) MUST display a dotted cue and render a floating tooltip card on hover/focus explaining its plain-English meaning, healthy vs. warning thresholds, and `qtmath` formula.
2. **Every Screen and Box Has a Help Modal (`?`)**: The top screen bar and every individual card header MUST include a `?` Help button that opens a clean, readable explanation drawer covering: (a) *What is happening here*, (b) *How to read the numbers*, and (c) *How this protects or grows your portfolio*.
3. **Interactive Graphs**: Every graph MUST support mouse-wheel zoom, `+` / `−` / `Reset` toolbar controls, quick date-range presets (`6M`, `1Y`, `2Y`, `YTD`, `2022`, `All`), Equity Y-axis mode switching (`$` / `%` / `Log`), click-and-drag horizontal pan, touch scrubbing on phones, a shaded `Gross − Net` friction-drag ribbon, `RiskSentinel` halt & high-stress market regime markers, and a synchronized hover crosshair with smart left/right readout flipping displaying exact date, dollar equity, percentage return, friction leakage, benchmark comparison, and drawdown at the hovered bar.

---

## 5. Automatic Background Paper-Soak Scheduler

1. **No Manual Run Buttons in Cockpit**: The Web Cockpit MUST NOT display ad-hoc manual backtest buttons. Research backtests are deterministic CLI/agent events (`fund backtest`), while forward Gate 3 simulation ticks occur automatically.
2. **Periodic Auto-Tick Daemon (Plane 1)**: When `fund cockpit` runs with `tick_seconds > 0` (configured via `--tick-seconds` or `FUND_AUTO_TICK_SECONDS` in `.env`, default `60` seconds), a background daemon thread executes `SoakRunner.step(..., mode=PAPER_LIVE)` across registered strategies on schedule and exposes `auto_tick` status (`enabled`, `interval_seconds`, `tick_count`, `last_tick_at`, `next_tick_at`) in `/api/overview`. The UI auto-refreshes telemetry silently without losing chart zoom or scroll state.
3. **Autonomous AI Desk Orchestrator Daemon (Plane 2)**: When `master_enabled && ai_orchestrator_enabled` is armed on `Setup`, `AiOrchestratorScheduler` monitors the configured US Eastern post-close slot (`Mon–Fri 16:15 ET` for `daily`, `Fridays 16:30 ET` for `weekly`, deduplicated per slot) and executes a bounded 4-stage R&D sprint (Alpaca `1d` data sync → configured LLM or deterministic fallback hypothesis proposals → up to `max_trials_per_sprint` purged walk-forward backtests + Gate 2 `RiskAuditor` checks → `performance-analyst` sprint wrap-up), streaming every decision into `Chat`. Operators MAY also trigger an immediate bounded paper-research sprint via `POST /api/orchestrator/run` (`Run Sprint Now` in `Setup`).

---

## 6. Security and Capital Risk Considerations

1. **Local Network & Air-Gapped Control Surface**: `fund cockpit` binds to `0.0.0.0` by default for private home-LAN access (pass `--host 127.0.0.1` to restrict strictly to loopback on untrusted networks). Configuration mutations (`POST /api/settings`, `POST /api/providers/test`) MUST be restricted exclusively to non-trading automation switches, local CLI path probes, and AI model/provider preferences; the Cockpit HTTP server MUST NEVER expose endpoints capable of unlocking `FUND_EXECUTION_MODE=LIVE` or submitting live broker orders.
2. **Secret Hygiene**: Cloud AI API keys submitted via Tab 4 MUST be written exclusively to the local git-ignored `.env` file and MUST be masked (`configured: true`, `hint: "••••XXXX"`) on all `GET` responses.
3. **Paper-Only Background Daemon**: The automatic background tick scheduler MUST execute strictly in `PAPER_LIVE` (or `ALPACA_PAPER` when explicitly configured for Gate 3 soak) and MUST NEVER instantiate `ALPACA_LIVE`.

---

## 7. References

### 7.1. Normative References

- **`[RFC2119]`** Bradner, S., "Key words for use in RFCs to Indicate Requirement Levels", BCP 14, RFC 2119, March 1997.
- **`[RFC8174]`** Leiba, B., "Ambiguity of Uppercase vs Lowercase in RFC 2119 Key Words", BCP 14, RFC 8174, May 2017.
- **`[MF-RFC-0001]`** CIO Orchestrator, "Documentation Style, Context Budgets, and Agent Handover Standard", [../governance/rfc-0001-doc-and-handover-standard.md](../governance/rfc-0001-doc-and-handover-standard.md), December 2026.
- **`[MF-RFC-0002]`** CIO Orchestrator, "Micro-Fund Charter, Dual Mandate, and Capital Promotion Gates", [../governance/rfc-0002-micro-fund-charter-and-gates.md](../governance/rfc-0002-micro-fund-charter-and-gates.md), December 2026.
- **`[MF-RFC-0200]`** Systems Architect, "Micro-Fund Platform Architecture and Lifecycle Blueprint", [./rfc-0200-platform-lifecycle-blueprint.md](./rfc-0200-platform-lifecycle-blueprint.md), December 2026.
- **`[MF-RFC-0201]`** Systems Architect & Execution Trader, "Point-in-Time Market Data Store, Audit Ledger, and Alpaca Adapter", [./rfc-0201-data-and-alpaca-adapter.md](./rfc-0201-data-and-alpaca-adapter.md), December 2026.
- **`[MF-RFC-0202]`** Systems Architect & Risk Sentinel, "Strategy Runtime, Purged Research Engine, and Risk Sentinel Middleware", [./rfc-0202-research-risk-and-simulation-engine.md](./rfc-0202-research-risk-and-simulation-engine.md), December 2026.

### 7.2. Informative References

- **`[MF-RFC-0101]`** Quant Educator & Risk Sentinel, "Uncertainty, Statistical Significance, and Anti-Overfitting Math", [../math/rfc-0101-uncertainty-and-statistical-truth.md](../math/rfc-0101-uncertainty-and-statistical-truth.md), December 2026.
- **`[MF-RFC-0103]`** Risk Sentinel, "Portfolio Construction, Factor Attribution, and Risk Sizing", [../math/rfc-0103-portfolio-construction-and-risk.md](../math/rfc-0103-portfolio-construction-and-risk.md), December 2026.
- **`[MF-RFC-0104]`** Execution Trader, "Market Microstructure, Execution Costs, and Derivatives Pricing", [../math/rfc-0104-execution-and-derivatives.md](../math/rfc-0104-execution-and-derivatives.md), December 2026.

---

## 8. Authors' Addresses

**Systems Architect (`systems-architect`)** — [`souls/systems-architect.md`](../../souls/systems-architect.md)  
**Quant Educator (`quant-educator`)** — [`souls/quant-educator.md`](../../souls/quant-educator.md)
