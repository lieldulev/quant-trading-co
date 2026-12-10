```text
Micro-Fund Working Group                                Alpha Researcher
Request for Comments: MF-RFC-0301                     Quant Micro-Fund
Category: Experimental (Gate 0 Hypotheses)                 December 2026
Status: Active (Approved for Gate 1 Backtest)
```

# Gate 0 Hypotheses: Regime-Filtered ETF Momentum and Cointegrated Pairs Reversion

## Abstract

This memo specifies our initial two Gate 0 strategy hypotheses (`[MF-RFC-0002, Section 4]`) on liquid US Equity and Macro ETFs (`1d` primary cadence, `1h` optional soak cadence). They are chosen deliberately to represent the two fundamental orthogonal poles of systematic trading—**trend/momentum** (`etf_regime_momentum`) and **market-neutral statistical arbitrage / mean reversion** (`etf_pairs_reversion`)—while exercising all core `qtmath` modules in a transparent, minimal-parameter form that educates the Principal.

## Status of This Memo

This memo records two **Gate 0** Experimental strategy specifications approved by `cio-orchestrator` for Gate 1 walk-forward testing. Neither strategy is authorized for live capital (`GATE_4_LIVE`).

## Copyright Notice

Copyright (c) 2026 Quant Micro-Fund Principal. Educational and internal research specification; not external financial advice.

## Table of Contents

1. [Introduction](#1-introduction)
   1.1. [Requirements Language](#11-requirements-language)
2. [Strategy 1: Regime-Filtered Cross-Asset ETF Momentum (`etf_regime_momentum`)](#2-strategy-1-regime-filtered-cross-asset-etf-momentum-etf_regime_momentum)
3. [Strategy 2: Cointegrated ETF Spread Mean Reversion (`etf_pairs_reversion`)](#3-strategy-2-cointegrated-etf-spread-mean-reversion-etf_pairs_reversion)
4. [Educational Contrast for the Principal](#4-educational-contrast-for-the-principal)
5. [Security and Capital Risk Considerations](#5-security-and-capital-risk-considerations)
6. [References](#6-references)
   6.1. [Normative References](#61-normative-references)
   6.2. [Informative References](#62-informative-references)
7. [Author's Address](#7-authors-address)

---

## 1. Introduction

A long-term equity portfolio naturally carries positive market beta ($\beta \approx 1.0$). To add genuine portfolio value rather than redundant market exposure, our initial research wave explores:
1. A **defensive regime-filtered momentum sleeve** that rotates into trending liquid ETFs during calm regimes and shifts to defensive cash/bonds when filtered HMM crisis probability spikes.
2. A **dollar-neutral cointegrated pairs sleeve** targeting $\beta \approx 0$ relative-value reversion.

### 1.1. Requirements Language

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in BCP 14 `[RFC2119]` `[RFC8174]`.

---

## 2. Strategy 1: Regime-Filtered Cross-Asset ETF Momentum (`etf_regime_momentum`)

- **Economic Counterparty Rationale**: Institutional pension rebalancers, slow committee mandates, and risk-parity funds adjust exposures gradually over weeks following macro shocks, creating medium-term positive autocorrelation (`5.2`) across liquid asset-class and sector ETFs—until sudden high-volatility liquidity panics cause sharp momentum crashes.
- **Universe**: Liquid US ETFs (`SPY`, `QQQ`, `XLK`, `XLE`, `XLF`, `TLT`, `GLD`).
- **Mathematical Model (`qtmath`)**:
  1. **Training Block (`fit`)**: Fit a 2-state Gaussian HMM (`fit_gaussian_hmm`) on benchmark `SPY` log returns (`log_returns`). State 0 (lower mean / higher volatility) denotes the *stressed* regime; State 1 denotes the *calm/trending* regime.
  2. **Causal Inference (`generate_intent` at $t$, traded at $t+1$)**:
     - Compute forward-only `hmm_filter` probability $P(\text{calm}_t \mid r_{1 \dots t})$ `[MF-RFC-0101, Section 4.5]`.
     - Score each risk ETF by volatility-normalized trailing momentum (sum of `log_returns` over lookback $L=60$ bars divided by trailing `annualize_vol`), keeping only assets with positive excess trend.
     - Weight top $K=3$ trending ETFs inversely to their trailing volatility, scaled by $P(\text{calm}_t)$; allocate residual defensive weight to `TLT`/cash when $P(\text{stressed}_t) > 0.60$ and `TLT` exhibits non-negative short trend.
- **Free Parameters**: Only 2 structural hyperparameters ($L=60$, $K=3$) to resist curve-fitting.
- **Falsification Criteria**: Reject at Gate 1/2 if net walk-forward `sharpe_t_stat < 2.0`, if `deflated_sharpe_ratio` fails to clear trial hurdle $N$, or if crisis drawdown exceeds buy-and-hold `SPY` without positive factor $\alpha$.

---

## 3. Strategy 2: Cointegrated ETF Spread Mean Reversion (`etf_pairs_reversion`)

- **Economic Counterparty Rationale**: Related equity index or sector baskets sharing underlying cash-flow drivers occasionally diverge due to temporary ETF flow imbalances (creation/redemption pressure or index rebalance flows) and revert as arbitrageurs and fundamental allocators close the gap.
- **Default Pair Universe**: Broad value vs. broad index or sector-linked liquid pairs (configurable pair `(A, B)`, default `("QQQ", "XLK")` or `("IVE", "SPY")`).
- **Mathematical Model (`qtmath`)**:
  1. **Training Block (`fit`)**:
     - Estimate OLS log-price `hedge_ratio` ($\beta, c$) and construct `spread` $s_t = \ln A_t - \beta \ln B_t$ `[MF-RFC-0102, Section 2.4]`.
     - Run `adf_test(s_train)` (`5.3`) and estimate `half_life_from_series(s_train)` (`5.4`).
     - **Stationarity Gate**: Strategy sets `active = True` for the upcoming out-of-sample block **only if** `adf_stat < -2.57` (10% stationarity gate) AND $2 \le t_{1/2} \le 40$ bars. If cointegration fails in training, the bot sits flat (`0.0` weights) during the next test fold!
  2. **Causal Inference (`generate_intent` at $t$, traded at $t+1$)**:
     - Compute rolling spread $z$-score over a window equal to $\max(10, \text{round}(2 \times t_{1/2}))$ past bars.
     - Enter dollar-neutral spread short ($-w_A, +\beta' w_B$ normalized to unit gross weight) when $z_t > +1.75$; enter spread long when $z_t < -1.75$; exit to flat when $|z_t| < 0.35$; emergency structural stop-out to flat if $|z_t| > 3.5$ (cointegration breakdown guard `[MF-RFC-0102, Section 5]`).
- **Falsification Criteria**: Reject if market $\beta$ exceeds $|\beta_{MKT}| > 0.20$ or if bid-ask spread friction (`spread_bps`) consumes $>50\%$ of gross spread-reversion P&L.

---

## 4. Educational Contrast for the Principal

Running these two bots side-by-side in Gate 1–3 illustrates the core duality of quant finance:
- `etf_regime_momentum` has a **lower win rate (~45–52%)** with **positive skew** (cuts losers/crisis regimes, rides multi-week trends).
- `etf_pairs_reversion` has a **higher win rate (~58–68%)** with **negative tail risk if cointegration breaks**—demonstrating why `adf_test`, `half_life`, and the $|z| > 3.5$ structural stop are mandatory.

---

## 5. Security and Capital Risk Considerations

1. **Short-Leg Borrow & Margin Safety**: `etf_pairs_reversion` shorts one liquid ETF leg against a long ETF leg. On cash-only or non-margin accounts, short legs cannot execute; `ExecutionRouter` MUST verify margin/shortability eligibility on Alpaca Paper/Live before submitting short orders.
2. **Regime Transition Whip-Saw**: Frequent daily toggling around $P(\text{stressed}) \approx 0.60$ would bleed `spread_bps`. Rebalancing MUST apply a minimum deadband threshold (`|w_new - w_current| > 0.05`) to suppress micro-churn.

---

## 6. References

### 6.1. Normative References

- **`[RFC2119]`** Bradner, S., "Key words for use in RFCs to Indicate Requirement Levels", BCP 14, RFC 2119, March 1997.
- **`[RFC8174]`** Leiba, B., "Ambiguity of Uppercase vs Lowercase in RFC 2119 Key Words", BCP 14, RFC 8174, May 2017.
- **`[MF-RFC-0002]`** CIO Orchestrator, "Micro-Fund Charter, Dual Mandate, and Capital Promotion Gates", [../governance/rfc-0002-micro-fund-charter-and-gates.md](../governance/rfc-0002-micro-fund-charter-and-gates.md), December 2026.
- **`[MF-RFC-0202]`** Systems Architect & Risk Sentinel, "Strategy Runtime, Purged Research Engine, and Risk Sentinel Middleware", [../architecture/rfc-0202-research-risk-and-simulation-engine.md](../architecture/rfc-0202-research-risk-and-simulation-engine.md), December 2026.
- **`[QTMATH]`** 51bodila, "quant-trading-math", GitHub Repository, https://github.com/51bodila/quant-trading-math.

### 6.2. Informative References

- **`[MF-RFC-0101]`** Quant Educator & Risk Sentinel, "Uncertainty, Statistical Significance, and Anti-Overfitting Math", [../math/rfc-0101-uncertainty-and-statistical-truth.md](../math/rfc-0101-uncertainty-and-statistical-truth.md), December 2026.
- **`[MF-RFC-0102]`** Alpha Researcher, "Time Series Memory, Volatility Clustering, and Stochastic Paths", [../math/rfc-0102-time-series-and-stochastic-paths.md](../math/rfc-0102-time-series-and-stochastic-paths.md), December 2026.

---

## 7. Author's Address

**Quantitative Alpha Researcher (`alpha-researcher`)**  
SOUL Specification: [`souls/alpha-researcher.md`](../../souls/alpha-researcher.md)
