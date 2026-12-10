```text
Micro-Fund Working Group                                Systems Architect
Request for Comments: MF-RFC-0200                     Quant Micro-Fund
Category: Standards Track                                  December 2026
Status: Active
```

# Micro-Fund Platform Architecture and Lifecycle Blueprint

## Abstract

This memo defines the pre-implementation software architecture for the personal quantitative trading micro-fund tool. In compliance with our Doc-First standard `[MF-RFC-0001]`, it specifies how a single deterministic platform supports every operational lifecycle—research, backtesting, risk auditing, multi-week real-data forward simulation, live broker execution, performance tracking, retrospective review, and Principal education—without code divergence between simulation and production.

## Status of This Memo

This document is an **Active** Standards Track specification approved by the Principal. Subsystem implementation details are decomposed into `[MF-RFC-0201]`, `[MF-RFC-0202]`, and `[MF-RFC-0203]`.

## Copyright Notice

Copyright (c) 2026 Quant Micro-Fund Principal. Internal engineering specification.

## Table of Contents

1. [Introduction](#1-introduction)
   1.1. [Requirements Language](#11-requirements-language)
2. [Core Architectural Principles](#2-core-architectural-principles)
3. [End-to-End Lifecycle Dataflow](#3-end-to-end-lifecycle-dataflow)
4. [Six Platform Subsystems](#4-six-platform-subsystems)
5. [Data Storage and Auditability Schema](#5-data-storage-and-auditability-schema)
6. [Locked Principal Scope Decisions](#6-locked-principal-scope-decisions)
7. [Security and Capital Risk Considerations](#7-security-and-capital-risk-considerations)
8. [References](#8-references)
   8.1. [Normative References](#81-normative-references)
   8.2. [Informative References](#82-informative-references)
9. [Author's Address](#9-authors-address)

---

## 1. Introduction

Most personal trading setups fail structurally because research happens in ad-hoc scripts, paper trading runs in a separate loop, and portfolio tracking lives in a spreadsheet. That split introduces translation bugs, hides discarded trial counts ($N$), and makes backtest-versus-live comparison impossible.

Our platform solves this by building **one modular local-first Python system** powered by `qtmath` `[QTMATH]` where a strategy bot is written **once** and promoted across Gates 1 through 4 `[MF-RFC-0002]` solely by switching the data/execution adapter and risk gate state.

### 1.1. Requirements Language

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in BCP 14 `[RFC2119]` `[RFC8174]`.

---

## 2. Core Architectural Principles

1. **Single Strategy Codepath**: A bot class implements a strict pure interface (`on_bar(point_in_time_snapshot) -> TargetIntent`). The bot NEVER knows whether it is running inside a 10-year historical walk-forward backtest, a 4-week real-data paper soak, or a live brokerage session.
2. **Deterministic Math Kernel**: All quantitative metrics, statistical tests, covariance shrinkage, sizing caps, and cost formulas MUST delegate to `qtmath` (vendored or pinned in `pyproject.toml`) `[MF-RFC-0100, Section 4]`.
3. **Append-Only Trial Ledger**: Every backtest invocation MUST automatically register a trial record in local storage so `n_trials` ($N$) for `deflated_sharpe_ratio` cannot be under-counted `[MF-RFC-0101, Section 4.3]`.
4. **Risk Sentinel as Mandatory Middleware**: Strategy intents NEVER reach an execution adapter directly; every order intent MUST pass through the independent Risk Sentinel pipeline, which enforces Fractional Kelly caps, GARCH vol scaling, gross exposure limits, and circuit breakers `[MF-RFC-0002, Section 5]`.
5. **Embedded Educational Explainability**: Every backtest report, simulation summary, and trade ticket exposes an `"Explain the Math"` digest linking the exact numbers to `[MF-RFC-0101]`–`[MF-RFC-0104]`.

---

## 3. End-to-End Lifecycle Dataflow

```
+-------------------+     +-----------------------+     +--------------------+
| 1. Market Data    | --> | 2. Strategy Bot       | --> | 3. Portfolio &     |
| (Point-in-Time    |     | (Pure Signal Intent,  |     |    Risk Sentinel   |
|  Hist / Live Feed)|     |  strict lag >= 1)     |     | (Shrinkage, Kelly, |
+-------------------+     +-----------------------+     |  ES/DD KillSwitch) |
                                                        +---------+----------+
                                                                  |
      +-----------------------------------------------------------+
      v
+--------------------+     +-----------------------+     +--------------------+
| 4. Execution Plane | --> | 5. Tracking & Review  | --> | 6. Principal       |
| - Backtest Sim     |     | (Shortfall, Factor    |     |    Cockpit &       |
| - Live-Data Paper  |     |  Alpha vs +10% Base,  |     |    Educator Briefs |
| - Live Broker API  |     |  Sim-vs-BT Drift)     |     | (Gate Approvals)   |
+--------------------+     +-----------------------+     +--------------------+
```

---

## 4. Six Platform Subsystems

### 4.1. Data & Feature Plane (`fund.data`)
- Ingests and caches historical OHLCV, corporate actions (splits/dividends), delisted/survivorship flags, benchmark factors (`MKT`, `SMB`, `HML`, risk-free rate), and real-time quotes (bid/ask/size).
- Enforces **Point-in-Time Views**: queries at timestamp $t$ CANNOT read rows with `available_at > t`.

### 4.2. Research & Validation Engine (`fund.research`)
- Wraps `qtmath.level02_statistics`, `level05_time_series`, and `level10_research_ml`.
- Provides purged walk-forward orchestration (`walk_forward_splits`), stationarity/cointegration scanners (`adf_test`, `half_life`), filtered regime models (`hmm_filter`), and automatic Trial Ledger logging outputting `sharpe_t_stat` and `deflated_sharpe_ratio`.

### 4.3. Strategy Runtime (`fund.strategies`)
- Registry of versioned bots, each linked by metadata header to its governing `docs/strategies/rfc-03XX-*.md` specification and current promotion Gate (`GATE_1_BACKTEST`, `GATE_3_SIM_SOAK`, `GATE_4_LIVE`).

### 4.4. Portfolio & Risk Sentinel (`fund.risk`)
- Wraps `qtmath.level03_linear_algebra`, `level04_calculus_optimization`, and `level08_portfolio_risk`.
- Computes Ledoit-Wolf shrunk covariance (`ledoit_wolf_covariance`), GARCH conditional volatility (`garch_next_variance`), Fractional Kelly sizing (`<= 0.5 * kelly_fraction`), daily 95%/99% `parametric_var` & `parametric_es`, historical tail ES, and hard drawdown circuit breakers.

### 4.5. Simulation & Execution Router (`fund.execution`)
- Wraps `qtmath.level09_microstructure`.
- **Mode A (`backtest`)**: Deducts `half_spread_cost_bps`, `sqrt_impact`, and broker fee schedules on every trade at `t + 1`.
- **Mode B (`paper_live`)**: Connects to **live market quotes** for our multi-week Gate 3 soak, simulating realistic bid/ask crossing and conservative queue fills without risking money, while recording `implementation_shortfall`.
- **Mode C (`live`)**: Routes authenticated orders to the broker API with `MAX_SPREAD_BPS` guards, TWAP/VWAP slicing, idempotency keys, and an emergency one-command `flatten-all` kill-switch.

### 4.6. Tracking, Retrospective, & Education Cockpit (`fund.cockpit`)
- CLI + rich interactive dashboard (local web UI or generative reports) covering:
  - Live/Simulated Equity Curve, Drawdown, and Cash/Exposure breakdown.
  - Factor Attribution (`ols_factor_loadings`) showing pure $\alpha$ versus market $\beta$.
  - Gate 3 Soak Scorecard comparing live-data simulation behavior against Gate 1 walk-forward expectations.
  - Educational Walkthrough Cards generated with `quant-educator` explaining each metric in plain English + worked arithmetic.

---

## 5. Data Storage and Auditability Schema

To keep the personal micro-fund fast, portable, and zero-ops:
- **Time-Series Market Store**: Columnar Parquet files partitioned by symbol and timeframe (`data/market/`), git-ignored and reproducible.
- **Operational & Audit Ledger**: Local SQLite / DuckDB database (`data/ledger.db`) storing:
  - `research_trials` (immutable trial counter $N$, git commit hash, parameter JSON, walk-forward metrics).
  - `orders` and `fills` (mode `paper_live` vs `live`, decision mid-price, fill price, spread bps, implementation shortfall).
  - `daily_nav` and `risk_snapshots` (portfolio weights, GARCH vol, VaR, ES, drawdown, factor loadings).

---

## 6. Locked Principal Scope Decisions

Per Principal confirmation on 2026-12-10, the v1 platform targets:

1. **Asset Class & Universe**: **US Equities & Liquid ETFs** (aligned with the Principal's +10% equity baseline, clean CAPM/Fama-French factor benchmarks, and tight liquid spreads).
2. **Brokerage & Market Data Integration**: **Alpaca** (`[MF-RFC-0201]`), utilizing its official REST/WebSocket API with commission-free US equities/ETFs, fractional shares, historical/real-time bar & quote feeds, and native Paper vs. Live API isolation behind a pluggable broker interface.
3. **Trading Timeframes**: Engine supports both **Daily (`1d`)** and **Intraday (`15m`, `1h`)** bars (`[MF-RFC-0202]`); first strategies begin on Daily/Swing bars to minimize spread drag while enabling intraday timeframes for faster Gate 3 live-data soak feedback.
4. **Cockpit Interface**: **Python CLI + Local Web Cockpit** (`[MF-RFC-0203]`) providing deterministic command-line execution alongside an interactive local web dashboard for portfolio NAV, walk-forward diagnostics, shortfall monitoring, and `quant-educator` math cards.

---

## 7. Security and Capital Risk Considerations

1. **Hard Air-Gap Between `paper_live` and `live`**: `live` mode MUST require BOTH (a) an explicit `FUND_EXECUTION_MODE=LIVE` environment flag not present in default `.env`, AND (b) a strategy Gate 4 cryptographic/config manifest signed off in git after the multi-week simulation soak.
2. **Credential Storage**: Broker API keys MUST reside exclusively in OS keychain or local untracked `.env` with **withdrawal permissions disabled** at the brokerage key level (trade + read-only permissions only).
3. **Clock & Stale-Feed Safety**: If live market quote timestamps lag wall-clock time beyond a configurable threshold (e.g., `> 5 seconds` intraday or missing daily close), the Execution Router MUST reject new order generation and alert the Principal.

---

## 8. References

### 8.1. Normative References

- **`[RFC2119]`** Bradner, S., "Key words for use in RFCs to Indicate Requirement Levels", BCP 14, RFC 2119, March 1997.
- **`[RFC8174]`** Leiba, B., "Ambiguity of Uppercase vs Lowercase in RFC 2119 Key Words", BCP 14, RFC 8174, May 2017.
- **`[MF-RFC-0001]`** CIO Orchestrator, "Documentation Style, Context Budgets, and Agent Handover Standard", [../governance/rfc-0001-doc-and-handover-standard.md](../governance/rfc-0001-doc-and-handover-standard.md), December 2026.
- **`[MF-RFC-0002]`** CIO Orchestrator, "Micro-Fund Charter, Dual Mandate, and Capital Promotion Gates", [../governance/rfc-0002-micro-fund-charter-and-gates.md](../governance/rfc-0002-micro-fund-charter-and-gates.md), December 2026.
- **`[QTMATH]`** 51bodila, "quant-trading-math", GitHub Repository, https://github.com/51bodila/quant-trading-math.

### 8.2. Informative References

- **`[MF-RFC-0100]`** Quant Educator, "Quantitative Trading Curriculum and the Discretionary-to-Quant Bridge", [../math/rfc-0100-curriculum-and-discretionary-bridge.md](../math/rfc-0100-curriculum-and-discretionary-bridge.md), December 2026.
- **`[MF-RFC-0101]`** Quant Educator & Risk Sentinel, "Uncertainty, Statistical Significance, and Anti-Overfitting Math", [../math/rfc-0101-uncertainty-and-statistical-truth.md](../math/rfc-0101-uncertainty-and-statistical-truth.md), December 2026.
- **`[MF-RFC-0103]`** Risk Sentinel, "Portfolio Construction, Factor Attribution, and Risk Sizing", [../math/rfc-0103-portfolio-construction-and-risk.md](../math/rfc-0103-portfolio-construction-and-risk.md), December 2026.
- **`[MF-RFC-0104]`** Execution Trader, "Market Microstructure, Execution Costs, and Derivatives Pricing", [../math/rfc-0104-execution-and-derivatives.md](../math/rfc-0104-execution-and-derivatives.md), December 2026.
- **`[MF-RFC-0201]`** Systems Architect & Execution Trader, "Point-in-Time Market Data Store, Audit Ledger, and Alpaca Adapter", [./rfc-0201-data-and-alpaca-adapter.md](./rfc-0201-data-and-alpaca-adapter.md), December 2026.
- **`[MF-RFC-0202]`** Systems Architect & Risk Sentinel, "Strategy Runtime, Purged Research Engine, and Risk Sentinel Middleware", [./rfc-0202-research-risk-and-simulation-engine.md](./rfc-0202-research-risk-and-simulation-engine.md), December 2026.
- **`[MF-RFC-0203]`** Systems Architect & Quant Educator, "CLI Operations and Local Web Cockpit Specification", [./rfc-0203-cli-and-web-cockpit.md](./rfc-0203-cli-and-web-cockpit.md), December 2026.

---

## 9. Author's Address

**Platform & Data Systems Architect (`systems-architect`)**  
SOUL Specification: [`souls/systems-architect.md`](../../souls/systems-architect.md)
