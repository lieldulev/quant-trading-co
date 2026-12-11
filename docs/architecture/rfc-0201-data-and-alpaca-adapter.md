```text
Micro-Fund Working Group              Systems Architect & Execution Trader
Request for Comments: MF-RFC-0201                     Quant Micro-Fund
Category: Standards Track                                  December 2026
Status: Active
```

# Point-in-Time Market Data Store, Audit Ledger, and Alpaca Adapter

## Abstract

This memo specifies the storage schemas, point-in-time data access rules, SQLite operational audit ledger, and Alpaca US Equities/ETFs integration (`fund.data`, `fund.ledger`, `fund.adapters.alpaca`) for the micro-fund platform `[MF-RFC-0200]`. It enforces strict temporal causality (`available_at <= as_of`), immutable multiple-testing trial logging, and air-gapped Paper versus Live brokerage endpoints.

## Status of This Memo

This memo is an active Standards Track specification governing data ingestion, persistence, and broker connectivity.

## Copyright Notice

Copyright (c) 2026 Quant Micro-Fund Principal. Internal engineering specification.

## Table of Contents

1. [Introduction](#1-introduction)
   1.1. [Requirements Language](#11-requirements-language)
2. [Point-in-Time Market Data Store (`fund.data`)](#2-point-in-time-market-data-store-funddata)
3. [Operational and Audit Ledger (`fund.ledger`)](#3-operational-and-audit-ledger-fundledger)
4. [Pluggable Broker Interface and Alpaca Adapter (`fund.adapters`)](#4-pluggable-broker-interface-and-alpaca-adapter-fundadapters)
5. [Offline Deterministic Fixture Feed](#5-offline-deterministic-fixture-feed)
6. [Security and Capital Risk Considerations](#6-security-and-capital-risk-considerations)
7. [References](#7-references)
   7.1. [Normative References](#71-normative-references)
   7.2. [Informative References](#72-informative-references)
8. [Authors' Addresses](#8-authors-addresses)

---

## 1. Introduction

Backtest leakage frequently enters at the data layer—reading daily bars before market close, omitting delisted tickers, or silently mixing paper simulation fills with live orders. This specification isolates market series and operational records behind strict point-in-time and mode-tagged contracts.

### 1.1. Requirements Language

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in BCP 14 `[RFC2119]` `[RFC8174]`.

---

## 2. Point-in-Time Market Data Store (`fund.data`)

### 2.1. Bar and Quote Record Schema

Every bar record (`1d`, `1h`, `15m`) MUST normalize timestamps to UTC and include:
- `symbol` (`str`, uppercase ticker, e.g., `SPY`, `XLK`, `XLE`, `TLT`, `GLD`).
- `timeframe` (`1d`, `1h`, `15m`).
- `bar_start` and `bar_end` (ISO-8601 UTC timestamps).
- `available_at` (UTC timestamp when the bar is finalized and legally readable by a signal; for `1d` US equities, `21:00:00Z` / `16:00 ET` close).
- `open`, `high`, `low`, `close` (split- and dividend-adjusted prices for return calculation, paired with `raw_close` where available), `volume`, `vwap`.
- `bid`, `ask`, `bid_size`, `ask_size` (top-of-book quote snapshot at `bar_end`, or conservative spread estimate when historical L1 quotes are absent).
- `survived` (`bool`, default `True`, preserving delisted tickers for `survivorship_bias` checks `[MF-RFC-0101]`).

### 2.2. Point-in-Time Query Rule

`MarketStore.get_bars(symbols, timeframe, as_of)` MUST filter `available_at <= as_of`. Any attempt by a strategy to query bars without an explicit `as_of` bound MUST raise a `LookAheadViolationError`.

### 2.3. Factor Benchmark Series

To support `[MF-RFC-0103]` attribution (`CAPM` and `Fama-French`), `MarketStore` maintains aligned daily excess-return series for `MKT` (market minus risk-free), `SMB` (size, proxied via small-minus-large ETF spread `IWM - SPY` when Kenneth French series are offline), `HML` (value-minus-growth `IVE - IVW`), and daily `rf`.

---

## 3. Operational and Audit Ledger (`fund.ledger`)

Persisted in local SQLite (`data/ledger.db`) with Write-Ahead Logging (`WAL`):

1. **`research_trials` (Append-Only)**: `trial_id` (monotonic integer $1 \dots N$), `created_at`, `strategy_id`, `rfc_id`, `timeframe`, `params_json`, `n_obs`, `sharpe_annual`, `sharpe_t_stat`, `deflated_sharpe`, `alpha_annual`, `max_drawdown`, `notes`. Deletion or `UPDATE` on `research_trials` MUST be blocked by SQLite triggers so $N$ is tamper-evident `[MF-RFC-0002, Section 5]`.
2. **`strategy_gates`**: Tracks each `strategy_id`'s active gate (`GATE_0_RFC` through `GATE_4_LIVE`), risk budget, comprehension sign-off flag, and soak start date.
3. **`orders` & `fills`**: Records `order_id`, `client_order_id` (idempotent UUID), `mode` (`backtest`, `paper_live`, `alpaca_paper`, `alpaca_live`), `strategy_id`, `symbol`, `side`, `qty`, `decision_mid`, `fill_price`, `spread_bps`, `impact_bps`, `commission`, and `shortfall_usd` (`implementation_shortfall` `[MF-RFC-0104]`).
4. **`nav_snapshots`**: Point-in-time `equity`, `cash`, `shares_json`, `gross_exposure`, `net_exposure`, `garch_vol`, `var_95`, `es_95`, and `drawdown` tagged by `mode`.
5. **`agent_decisions` (Append-Only Fund Log)**: Monotonic `decision_id` (`1..M`), `timestamp` (UTC), `agent_seat` (`cio-orchestrator`, `alpha-researcher`, `risk-sentinel`, `systems-architect`, `execution-trader`, `performance-analyst`, `quant-educator`), `action_type` (`DATA_SYNC`, `BACKTEST`, `RISK_AUDIT`, `RISK_SIZE`, `EXECUTE`, `HOLD`, `GATE_UPDATE`, `BRIEFING`, `RETRO`), `strategy_id`, `trial_id`, `oneliner` (self-contained single line carrying all critical quantitative/operational data), and `reasoning` (single paragraph expanding strictly on *why* the decision was made without repeating raw tables). Protected by `BEFORE UPDATE` and `BEFORE DELETE` SQLite triggers.

---

## 4. Pluggable Broker Interface and Alpaca Adapter (`fund.adapters`)

All external venues implement `MarketDataProvider` (`fetch_historical_bars`, `fetch_latest_quotes`) and `BrokerExecutionAdapter` (`get_account`, `get_positions`, `submit_order`, `cancel_all_orders`, `flatten_all_positions`).

### 4.1. Alpaca US Equities Implementation (`fund.adapters.alpaca`)

Communicates over HTTPS REST (using standard library `urllib` / `alpaca-py` compatible endpoints so zero external C-extension bloat is required):
- **Market Data Base URL**: `https://data.alpaca.markets/v2/stocks` (`bars` and `quotes/latest`, feed `iex` by default or `sip` if subscribed).
- **Paper Trading Base URL**: `https://paper-api.alpaca.markets/v2` (reads `ALPACA_PAPER_API_KEY` and `ALPACA_PAPER_SECRET_KEY`).
- **Live Trading Base URL**: `https://api.alpaca.markets/v2` (reads `ALPACA_LIVE_API_KEY` and `ALPACA_LIVE_SECRET_KEY`).
- **Hard Air-Gap**: Live endpoint instantiation MUST fail closed unless `FUND_EXECUTION_MODE=LIVE` is set AND the strategy holds `GATE_4_LIVE` in `strategy_gates` `[MF-RFC-0200, Section 7]`.

---

## 5. Offline Deterministic Fixture Feed

So that `pytest`, educational labs, and local CLI demos work immediately before Alpaca keys are configured, `fund.data.fixtures` provides a seeded, realistic multi-regime US ETF dataset (`SPY`, `QQQ`, `IWM`, `XLK`, `XLE`, `XLF`, `TLT`, `GLD`, `IVE`, `IVW`) exhibiting realistic volatility clustering, cointegrated pairs, bid-ask spreads, and regime shifts—clearly tagged `source="synthetic_fixture"` so synthetic runs can NEVER satisfy Gate 1–4 promotion for real capital.

---

## 6. Security and Capital Risk Considerations

1. **Separate Paper and Live Credentials**: Users MUST store Paper and Live Alpaca keys in distinct environment variables (`ALPACA_PAPER_*` vs. `ALPACA_LIVE_*`) so switching endpoints cannot reuse credentials accidentally.
2. **Stale Quote Rejection**: `fetch_latest_quotes` MUST validate quote age against wall-clock UTC; quotes older than `max_quote_age_seconds` halt order submission.

---

## 7. References

### 7.1. Normative References

- **`[RFC2119]`** Bradner, S., "Key words for use in RFCs to Indicate Requirement Levels", BCP 14, RFC 2119, March 1997.
- **`[RFC8174]`** Leiba, B., "Ambiguity of Uppercase vs Lowercase in RFC 2119 Key Words", BCP 14, RFC 8174, May 2017.
- **`[MF-RFC-0002]`** CIO Orchestrator, "Micro-Fund Charter, Dual Mandate, and Capital Promotion Gates", [../governance/rfc-0002-micro-fund-charter-and-gates.md](../governance/rfc-0002-micro-fund-charter-and-gates.md), December 2026.
- **`[MF-RFC-0200]`** Systems Architect, "Micro-Fund Platform Architecture and Lifecycle Blueprint", [./rfc-0200-platform-lifecycle-blueprint.md](./rfc-0200-platform-lifecycle-blueprint.md), December 2026.

### 7.2. Informative References

- **`[MF-RFC-0101]`** Quant Educator & Risk Sentinel, "Uncertainty, Statistical Significance, and Anti-Overfitting Math", [../math/rfc-0101-uncertainty-and-statistical-truth.md](../math/rfc-0101-uncertainty-and-statistical-truth.md), December 2026.
- **`[MF-RFC-0103]`** Risk Sentinel, "Portfolio Construction, Factor Attribution, and Risk Sizing", [../math/rfc-0103-portfolio-construction-and-risk.md](../math/rfc-0103-portfolio-construction-and-risk.md), December 2026.
- **`[MF-RFC-0104]`** Execution Trader, "Market Microstructure, Execution Costs, and Derivatives Pricing", [../math/rfc-0104-execution-and-derivatives.md](../math/rfc-0104-execution-and-derivatives.md), December 2026.

---

## 8. Authors' Addresses

**Systems Architect (`systems-architect`)** — [`souls/systems-architect.md`](../../souls/systems-architect.md)  
**Execution Trader (`execution-trader`)** — [`souls/execution-trader.md`](../../souls/execution-trader.md)
