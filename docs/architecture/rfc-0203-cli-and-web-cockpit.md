```text
Micro-Fund Working Group                Systems Architect & Quant Educator
Request for Comments: MF-RFC-0203                     Quant Micro-Fund
Category: Standards Track                                  December 2026
Status: Active
```

# CLI Operations and Local Web Cockpit Specification

## Abstract

This memo specifies the human and AI-agent operational interfaces for the micro-fund platform: the deterministic command-line interface (`fund.cli`) and the local web cockpit (`fund.cockpit`) `[MF-RFC-0200]`. Together they support data sync, purged walk-forward research, Gate 2 risk audits, Gate 3 multi-week live-data simulation soak operations, retrospective generation, emergency kill-switches, and embedded `quant-educator` mathematical explainers.

## Status of This Memo

This memo is an active Standards Track specification for operator UX and automated CLI orchestration.

## Copyright Notice

Copyright (c) 2026 Quant Micro-Fund Principal. Internal engineering specification.

## Table of Contents

1. [Introduction](#1-introduction)
   1.1. [Requirements Language](#11-requirements-language)
2. [Deterministic CLI Commands (`fund.cli`)](#2-deterministic-cli-commands-fundcli)
3. [Local Web Cockpit Architecture (`fund.cockpit`)](#3-local-web-cockpit-architecture-fundcockpit)
4. [Embedded Educational Explainability Cards](#4-embedded-educational-explainability-cards)
5. [Security and Capital Risk Considerations](#5-security-and-capital-risk-considerations)
6. [References](#6-references)
   6.1. [Normative References](#61-normative-references)
   6.2. [Informative References](#62-informative-references)
7. [Authors' Addresses](#7-authors-addresses)

---

## 1. Introduction

Because our micro-fund pairs autonomous AI Desk Agents with an active human Principal, the platform requires two synchronized surfaces reading from the exact same SQLite ledger and Parquet market store `[MF-RFC-0201]`:
1. **CLI (`python -m fund ...`)**: Structured terminal and JSON output for deterministic runs, scheduled cron ticks during the multi-week Gate 3 simulation soak, and agent verification.
2. **Local Web Cockpit**: Visual dashboard bound strictly to `127.0.0.1` rendering portfolio performance, risk/factor attribution, trial-adjusted research scorecards, shortfall logs, and educational cards.

### 1.1. Requirements Language

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in BCP 14 `[RFC2119]` `[RFC8174]`.

---

## 2. Deterministic CLI Commands (`fund.cli`)

The CLI MUST expose the following lifecycle subcommands:

- `fund status`: Prints desk overview, market store inventory, Alpaca credential readiness (Paper vs. Live), total logged research trials $N$, strategy gate states, and latest NAV/risk snapshot.
- `fund data sync [--source alpaca|fixture] [--symbols ...] [--timeframe 1d|1h|15m]`: Populates or updates the point-in-time `MarketStore`.
- `fund backtest <strategy_id> [--timeframe 1d|1h|15m] [--capital 100000]`: Executes purged walk-forward validation, logs trial $N$, runs factor attribution, and prints the Gate 1 dossier.
- `fund audit <trial_id>`: Runs `RiskAuditor` (`risk-sentinel` programmatic checks `[MF-RFC-0202]`) producing a `PASS` or `VETO` breakdown with exact `qtmath` diagnostics.
- `fund soak step [--mode paper_live|alpaca_paper] [--strategy <id>]`: Executes one deterministic forward simulation cycle against latest market quotes, passing intents through `RiskSentinel` and logging simulated/paper fills plus `implementation_shortfall`.
- `fund retro [--strategy <id>] [--mode ...]`: Generates an `[MF-RFC-0001]`-compliant Markdown summary of cumulative performance, factor $\alpha/\beta$, shortfall calibration ratio, and risk incidents.
- `fund explain <topic_or_trial_id>`: Prints an interactive `quant-educator` plain-English + worked-arithmetic walkthrough for a concept or specific trial's numbers.
- `fund flatten-all [--mode paper_live|alpaca_paper|alpaca_live]`: Emergency circuit-breaker command canceling all open orders and flattening positions.
- `fund cockpit [--host 127.0.0.1] [--port 8765]`: Starts the local Web Cockpit server.

---

## 3. Local Web Cockpit Architecture (`fund.cockpit`)

To avoid fragile frontend build toolchains or heavy framework dependencies, `fund.cockpit` runs on Python's built-in HTTP server (or lightweight ASGI if present) serving a clean JSON REST API (`/api/overview`, `/api/trials`, `/api/trials/<id>`, `/api/soak`, `/api/curriculum`, `/api/souls`) consumed by a zero-dependency modern HTML/CSS/SVG single-page application:

1. **Overview & Gate Pipeline Tab**: Strategy cards showing current Gate (`Gate 0`–`Gate 4`), live/paper NAV equity & drawdown SVG charts, current weights, daily `VaR_95`, `ES_95`, GARCH volatility, and circuit-breaker health.
2. **Research & Trial Ledger Tab**: Every backtest ever run ($1 \dots N$), comparing raw Sharpe against the pure-luck hurdle `expected_max_sharpe(N, sr_std)`, `sharpe_t_stat`, Deflated Sharpe probability, and `risk-sentinel` audit verdict (`PASS`/`VETO`).
3. **Factor Alpha vs. +10% Baseline Tab**: Decomposes strategy returns into true intercept $\alpha$ versus `MKT`, `SMB`, and `HML` factor beta, plus volatility drag ($\mu - \sigma^2/2$).
4. **Execution & Soak Shortfall Tab**: Order/fill blotter tracking quoted `spread_bps`, `sqrt_impact`, and realized `implementation_shortfall` across our multi-week Gate 3 simulation soak.
5. **Quant Academy & Desk SOULs Tab**: Interactive formula Explorer and "Explain My Numbers" cards wired live to your actual backtest/simulation metrics, alongside the 7 Desk SOUL cards.

---

## 4. Embedded Educational Explainability Cards

Per our Educational Mandate `[MF-RFC-0002, Section 2]`, clicking or inspecting any core metric in the Cockpit (Sharpe `t-stat`, Deflated Sharpe `SR0`, `Alpha`, `Half-Kelly`, `ES_95`, `Half-Life`, `Implementation Shortfall`) displays:
1. **Plain Meaning** in one sentence.
2. **Live Worked Arithmetic** plugging the *selected trial's actual numbers* step by step into the `qtmath` formula.
3. **Discretionary Investor Comparison** (how this differs from multi-year fundamental holding) and link to `[MF-RFC-0101]`–`[MF-RFC-0104]`.

---

## 5. Security and Capital Risk Considerations

1. **Loopback-Only Binding**: `fund cockpit` MUST bind strictly to `127.0.0.1` by default and MUST NOT expose live order-submission mutations over unauthenticated HTTP GET endpoints.
2. **Read-Only Live Isolation in Web UI**: During Phase 1–3, the Web Cockpit is strictly an observability, research, and paper-soak analysis surface; transitioning any strategy to `GATE_4_LIVE` requires explicit CLI/manifest confirmation by the Principal.

---

## 6. References

### 6.1. Normative References

- **`[RFC2119]`** Bradner, S., "Key words for use in RFCs to Indicate Requirement Levels", BCP 14, RFC 2119, March 1997.
- **`[RFC8174]`** Leiba, B., "Ambiguity of Uppercase vs Lowercase in RFC 2119 Key Words", BCP 14, RFC 8174, May 2017.
- **`[MF-RFC-0001]`** CIO Orchestrator, "Documentation Style, Context Budgets, and Agent Handover Standard", [../governance/rfc-0001-doc-and-handover-standard.md](../governance/rfc-0001-doc-and-handover-standard.md), December 2026.
- **`[MF-RFC-0002]`** CIO Orchestrator, "Micro-Fund Charter, Dual Mandate, and Capital Promotion Gates", [../governance/rfc-0002-micro-fund-charter-and-gates.md](../governance/rfc-0002-micro-fund-charter-and-gates.md), December 2026.
- **`[MF-RFC-0200]`** Systems Architect, "Micro-Fund Platform Architecture and Lifecycle Blueprint", [./rfc-0200-platform-lifecycle-blueprint.md](./rfc-0200-platform-lifecycle-blueprint.md), December 2026.
- **`[MF-RFC-0201]`** Systems Architect & Execution Trader, "Point-in-Time Market Data Store, Audit Ledger, and Alpaca Adapter", [./rfc-0201-data-and-alpaca-adapter.md](./rfc-0201-data-and-alpaca-adapter.md), December 2026.
- **`[MF-RFC-0202]`** Systems Architect & Risk Sentinel, "Strategy Runtime, Purged Research Engine, and Risk Sentinel Middleware", [./rfc-0202-research-risk-and-simulation-engine.md](./rfc-0202-research-risk-and-simulation-engine.md), December 2026.

### 6.2. Informative References

- **`[MF-RFC-0101]`** Quant Educator & Risk Sentinel, "Uncertainty, Statistical Significance, and Anti-Overfitting Math", [../math/rfc-0101-uncertainty-and-statistical-truth.md](../math/rfc-0101-uncertainty-and-statistical-truth.md), December 2026.
- **`[MF-RFC-0102]`** Alpha Researcher, "Time Series Memory, Volatility Clustering, and Stochastic Paths", [../math/rfc-0102-time-series-and-stochastic-paths.md](../math/rfc-0102-time-series-and-stochastic-paths.md), December 2026.
- **`[MF-RFC-0103]`** Risk Sentinel, "Portfolio Construction, Factor Attribution, and Risk Sizing", [../math/rfc-0103-portfolio-construction-and-risk.md](../math/rfc-0103-portfolio-construction-and-risk.md), December 2026.
- **`[MF-RFC-0104]`** Execution Trader, "Market Microstructure, Execution Costs, and Derivatives Pricing", [../math/rfc-0104-execution-and-derivatives.md](../math/rfc-0104-execution-and-derivatives.md), December 2026.

---

## 7. Authors' Addresses

**Systems Architect (`systems-architect`)** — [`souls/systems-architect.md`](../../souls/systems-architect.md)  
**Quant Educator (`quant-educator`)** — [`souls/quant-educator.md`](../../souls/quant-educator.md)
