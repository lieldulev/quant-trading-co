```text
Micro-Fund Working Group                 Systems Architect & Risk Sentinel
Request for Comments: MF-RFC-0202                     Quant Micro-Fund
Category: Standards Track                                  December 2026
Status: Active
```

# Strategy Runtime, Purged Research Engine, and Risk Sentinel Middleware

## Abstract

This memo specifies the unified strategy interface (`fund.strategies`), the purged walk-forward research and attribution engine (`fund.research`), the mandatory Risk Sentinel sizing and circuit-breaker middleware (`fund.risk`), and the microstructure cost/fill simulator (`fund.execution`) powered by `qtmath` `[QTMATH]`.

## Status of This Memo

This memo is an active Standards Track specification implementing the mathematical and risk invariants of `[MF-RFC-0002]`, `[MF-RFC-0101]`, `[MF-RFC-0102]`, `[MF-RFC-0103]`, and `[MF-RFC-0104]`.

## Copyright Notice

Copyright (c) 2026 Quant Micro-Fund Principal. Internal engineering specification.

## Table of Contents

1. [Introduction](#1-introduction)
   1.1. [Requirements Language](#11-requirements-language)
2. [Unified Strategy Contract (`fund.strategies`)](#2-unified-strategy-contract-fundstrategies)
3. [Purged Research & Attribution Engine (`fund.research`)](#3-purged-research--attribution-engine-fundresearch)
4. [Risk Sentinel Middleware (`fund.risk`)](#4-risk-sentinel-middleware-fundrisk)
5. [Execution Cost & Gate 3 Paper-Live Simulator (`fund.execution`)](#5-execution-cost--gate-3-paper-live-simulator-fundexecution)
6. [Security and Capital Risk Considerations](#6-security-and-capital-risk-considerations)
7. [References](#7-references)
   7.1. [Normative References](#71-normative-references)
   7.2. [Informative References](#72-informative-references)
8. [Authors' Addresses](#8-authors-addresses)

---

## 1. Introduction

To guarantee zero behavioral drift across historical research (Gate 1), risk audits (Gate 2), multi-week real-data paper soaks (Gate 3), and Alpaca execution (Gate 4), strategies emit pure target portfolio weights or signal convictions that pass through identical Risk Sentinel and Execution pipelines in every mode.

### 1.1. Requirements Language

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in BCP 14 `[RFC2119]` `[RFC8174]`.

---

## 2. Unified Strategy Contract (`fund.strategies`)

Every strategy inherits from `BaseStrategy` and declares:
- `strategy_id` (`str`), `rfc_id` (`str`, e.g., `MF-RFC-0301`), `symbols` (`tuple[str, ...]`), `timeframe` (`1d`, `1h`, or `15m`), `warmup_bars` (`int`).
- `fit(train_slice) -> None`: Optional parameter estimation (e.g., `hedge_ratio`, `fit_gaussian_hmm`) invoked **strictly** on historical walk-forward training blocks—never on out-of-sample test bars.
- `generate_intent(market_view) -> SignalIntent`: Pure function reading `market_view` (bounded strictly at `available_at <= decision_time`) and returning raw target weights `dict[str, float]` plus human-readable `rationale` diagnostics for the Cockpit.
- **Causal Lag Enforcement**: Intents generated at bar index $t$ are executed against bar $t + 1$ (`lag >= 1`) `[MF-RFC-0101, Section 4.1]`.

---

## 3. Purged Research & Attribution Engine (`fund.research`)

1. **Walk-Forward Execution**: Uses `qtmath.level10_research_ml.walk_forward_splits(n, train_size, test_size, purge)` so `strategy.fit()` sees only purged past blocks and `generate_intent()` is scored strictly out-of-sample across stitched test folds.
2. **Automatic Trial Registration**: Upon completion, `BacktestRunner` writes a permanent row to `research_trials` `[MF-RFC-0201]` and reads the cumulative trial count $N$ (across the strategy family or fund) to compute `expected_max_sharpe(N, sr_std)` and `deflated_sharpe_ratio(...)`.
3. **Factor Attribution vs. +10% Baseline**: Calls `qtmath.level08_portfolio_risk.ols_factor_loadings` against `MKT`, `SMB`, and `HML` to report annualized net $\alpha$, market $\beta$, factor loadings, `sharpe_t_stat`, `volatility_drag_growth`, `parametric_var`, `parametric_es`, and `max_drawdown`.

---

## 4. Risk Sentinel Middleware (`fund.risk`)

Every `SignalIntent` passes through `RiskSentinel.approve_and_size(intent, portfolio_state, trailing_returns) -> ApprovedTarget` before orders are created:

1. **Anti-Martingale Guard**: Rejects any intent that scales gross exposure upward solely as a function of consecutive losing trades or active drawdown `[MF-RFC-0002, Section 5]`.
2. **Ledoit-Wolf Covariance & Conditioning Check**: Computes `ledoit_wolf_covariance` (`qtmath.level03_linear_algebra`) on trailing asset returns and checks `is_positive_semidefinite` and `condition_number`.
3. **GARCH Volatility & Half-Kelly Ceiling**: Forecasts conditional volatility via `garch_next_variance` (`qtmath.level05_time_series`), caps single-position and gross portfolio leverage to $\le 0.5 \times$ continuous/discrete Kelly (`kelly_fraction`, default `0.25x` Quarter-Kelly for initial live tranches), and scales exposure down when forecast vol exceeds target portfolio volatility.
4. **Tail & Drawdown Circuit Breakers**: Computes daily 95% `parametric_var`, `parametric_es`, and running `max_drawdown`. If daily loss exceeds the configured `ES_95` multiple or strategy drawdown breaches `max_drawdown_limit` (default `12%` per bot), `RiskSentinel` trips `HALT_AND_FLATTEN`, overriding target weights to `0.0`.

---

## 5. Execution Cost & Gate 3 Paper-Live Simulator (`fund.execution`)

For every weight delta $\Delta w_i$ approved by `RiskSentinel`:

1. **Spread Guard**: Computes `spread_bps(bid, ask)` (`qtmath.level09_microstructure`). If `spread_bps > max_spread_bps` (default `25 bps` for liquid US ETFs), non-emergency entry orders are deferred.
2. **Realistic Fill Pricing**:
   - Buy orders pay `ask + mid * sqrt_impact(sigma, order_qty, adv_qty, y)`; sell orders receive `bid - mid * sqrt_impact(...)`.
   - When order participation $Q / V$ exceeds `slice_threshold` (default `0.25%` of bar volume), `ExecutionRouter` slices the parent order across child TWAP/VWAP tranches `[MF-RFC-0104, Section 2.3]`.
3. **Implementation Shortfall Logging**: Calls `implementation_shortfall(side, decision_mid, fill_prices, fill_quantities)` on every completed order and records `shortfall_usd` and `shortfall_bps` to `fund.ledger`.
4. **Gate 2 Automated Red-Team Audit (`RiskAuditor`)**: Programmatically evaluates any backtest or simulation dossier against all five `[MF-RFC-0002, Gate 2]` veto checks and emits an itemized `PASS` or `VETO` report.

---

## 6. Security and Capital Risk Considerations

1. **Fail-Closed Risk Middleware**: Any unhandled exception, NaN return series, non-PSD covariance, or missing quote inside `RiskSentinel` MUST default to **zero new risk** (rejecting entries while permitting risk-reducing exits).
2. **Intraday Annualization Scaling**: Period annualization factors MUST match bar frequency (`252` for `1d`, `252 * 6.5 = 1638` for `1h` US equity regular hours, `252 * 26 = 6552` for `15m`) so Sharpe and volatility numbers are never mis-scaled.

---

## 7. References

### 7.1. Normative References

- **`[RFC2119]`** Bradner, S., "Key words for use in RFCs to Indicate Requirement Levels", BCP 14, RFC 2119, March 1997.
- **`[RFC8174]`** Leiba, B., "Ambiguity of Uppercase vs Lowercase in RFC 2119 Key Words", BCP 14, RFC 8174, May 2017.
- **`[MF-RFC-0002]`** CIO Orchestrator, "Micro-Fund Charter, Dual Mandate, and Capital Promotion Gates", [../governance/rfc-0002-micro-fund-charter-and-gates.md](../governance/rfc-0002-micro-fund-charter-and-gates.md), December 2026.
- **`[MF-RFC-0200]`** Systems Architect, "Micro-Fund Platform Architecture and Lifecycle Blueprint", [./rfc-0200-platform-lifecycle-blueprint.md](./rfc-0200-platform-lifecycle-blueprint.md), December 2026.
- **`[MF-RFC-0201]`** Systems Architect & Execution Trader, "Point-in-Time Market Data Store, Audit Ledger, and Alpaca Adapter", [./rfc-0201-data-and-alpaca-adapter.md](./rfc-0201-data-and-alpaca-adapter.md), December 2026.
- **`[QTMATH]`** 51bodila, "quant-trading-math", GitHub Repository, https://github.com/51bodila/quant-trading-math.

### 7.2. Informative References

- **`[MF-RFC-0101]`** Quant Educator & Risk Sentinel, "Uncertainty, Statistical Significance, and Anti-Overfitting Math", [../math/rfc-0101-uncertainty-and-statistical-truth.md](../math/rfc-0101-uncertainty-and-statistical-truth.md), December 2026.
- **`[MF-RFC-0102]`** Alpha Researcher, "Time Series Memory, Volatility Clustering, and Stochastic Paths", [../math/rfc-0102-time-series-and-stochastic-paths.md](../math/rfc-0102-time-series-and-stochastic-paths.md), December 2026.
- **`[MF-RFC-0103]`** Risk Sentinel, "Portfolio Construction, Factor Attribution, and Risk Sizing", [../math/rfc-0103-portfolio-construction-and-risk.md](../math/rfc-0103-portfolio-construction-and-risk.md), December 2026.
- **`[MF-RFC-0104]`** Execution Trader, "Market Microstructure, Execution Costs, and Derivatives Pricing", [../math/rfc-0104-execution-and-derivatives.md](../math/rfc-0104-execution-and-derivatives.md), December 2026.

---

## 8. Authors' Addresses

**Systems Architect (`systems-architect`)** — [`souls/systems-architect.md`](../../souls/systems-architect.md)  
**Chief Risk & Validation Officer (`risk-sentinel`)** — [`souls/risk-sentinel.md`](../../souls/risk-sentinel.md)
