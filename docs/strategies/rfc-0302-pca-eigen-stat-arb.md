```text
Micro-Fund Working Group                                Alpha Researcher
Request for Comments: MF-RFC-0302                     Quant Micro-Fund
Category: Experimental (Gate 0 Hypothesis)                 December 2026
Status: Active (Approved for Gate 1 Backtest)
```

# Gate 0 Hypothesis: PCA Eigen-Portfolio Statistical Arbitrage (`pca_stat_arb`)

## Abstract

This memo specifies a market-neutral, multi-ETF statistical arbitrage strategy (`pca_stat_arb`) on liquid US sector and style ETFs (`1d` cadence). Rather than relying on a fragile single pair (such as `XLK/QQQ`), the bot decomposes cross-sectional returns using Principal Component Analysis (`qtmath` Level 3) to strip out common macro factors and trades mean reversion exclusively on the orthogonal idiosyncratic residuals that pass stationarity checks.

## Status of This Memo

This memo records a **Gate 0** Experimental strategy specification approved by `cio-orchestrator` for Gate 1 purged walk-forward testing. Not authorized for live capital (`GATE_4_LIVE`).

## Copyright Notice

Copyright (c) 2026 Quant Micro-Fund Principal. Educational and internal research specification; not external financial advice.

---

## 1. Economic Counterparty Rationale

Institutional ETF creation/redemption waves, sector rotation headlines, and passive index rebalances routinely push individual sector ETFs temporarily away from the valuation plane implied by broad equity, interest-rate, and style factors. Liquidity providers who absorb these temporary idiosyncratic dislocations earn mean-reversion alpha as arbitrageurs and fundamental allocators close the residual gap over 3–20 trading days.

### 1.1. Requirements Language

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in BCP 14 `[RFC2119]` `[RFC8174]`.

---

## 2. Universe and Mathematical Model (`qtmath`)

- **Universe**: Liquid US Sector & Equity ETFs (`XLK`, `XLF`, `XLE`, `XLV`, `XLI`, `XLP`, `XLY`, `XLU`, `IVE`, `IVW`, with `SPY` for factor attribution).
- **Training Block (`fit`, strictly causal on past walk-forward fold)**:
  1. Compute daily `log_returns` matrix $R \in \mathbb{R}^{T \times M}$ across the $M$ sector ETFs.
  2. Estimate the shrunk covariance matrix via `ledoit_wolf_covariance(R)` (`qtmath` Level 3.5) and extract the top $K$ principal components ($K=2$, capturing broad market + growth/value-rates rotation) via `pca_from_covariance` (`qtmath` Level 3.2).
  3. Project out the $K$ eigen-factors to obtain each ETF's orthogonal residual return stream $\varepsilon_{i,t}$ and cumulative residual spread $S_{i,t} = \sum_{\tau \le t} \varepsilon_{i,\tau}$.
  4. Estimate each ETF's residual mean-reversion speed via `half_life_from_series` and stationarity via `adf_test` (`qtmath` Level 5.3–5.4). Retain only ETFs whose training residual is stationary (`adf_stat < -2.35`) with actionable half-life ($2 \le t_{1/2} \le 40$ days).
- **Causal Inference (`generate_intent` at $t$, executed at $t+1$)**:
  1. Compute trailing window ($W = 30$ bars) cumulative orthogonal residual $s$-score ($z_{i,t}$) using the frozen training eigen-loadings (zero look-ahead).
  2. Go **long** stationary ETFs with $z_{i,t} < -z_{\text{entry}}$ (`1.50`) and **short** stationary ETFs with $z_{i,t} > +z_{\text{entry}}$ (`1.50`), exiting when $|z_{i,t}| < z_{\text{exit}}$ (`0.35`) or stopping flat on structural breaks ($|z_{i,t}| > 3.50$).
  3. Enforce strict **dollar-neutrality** ($\sum_i w_i = 0$) and cap gross exposure to `gross_target <= 0.85` (subject to `RiskSentinel` Half/Quarter-Kelly and `ES_95` circuit breakers).

---

## 3. Free Parameters & Falsification Criteria

- **Free Parameters**: `n_factors` (`2`, bounds `1..3`), `entry_z` (`1.50`, bounds `1.1..2.4`), `exit_z` (`0.35`, bounds `0.1..0.7`), `lookback` (`30`, bounds `15..60`).
- **Falsification Criteria**: Reject at Gate 2 if `sharpe_t_stat < 2.0`, `deflated_sharpe < 65%`, $|\beta_{\text{MKT}}| > 0.25$, `max_drawdown > 12%`, or execution friction consumes $> 55\%$ of gross gains.

---

## 4. Educational Value for the Principal

Teaches **Eigen-Portfolios & Factor Neutralization** (`[MF-RFC-0103]`): how institutional stat-arb desks decompose correlated markets into independent orthogonal drivers so every dollar bet is pure relative value rather than disguised stock-market beta.

---

## 5. Security and Capital Risk Considerations

Short ETF legs require margin/shortability eligibility on Alpaca Paper/Live; `ExecutionRouter` MUST floor short quantities to whole shares and enforce the 25 bps spread guard `[MF-RFC-0202]`.

---

## 6. References

- **`[MF-RFC-0002]`** Micro-Fund Charter & 5-Gate Lifecycle, [../governance/rfc-0002-micro-fund-charter-and-gates.md](../governance/rfc-0002-micro-fund-charter-and-gates.md).
- **`[MF-RFC-0102]`** Time Series Memory & Cointegration, [../math/rfc-0102-time-series-and-stochastic-paths.md](../math/rfc-0102-time-series-and-stochastic-paths.md).
- **`[MF-RFC-0103]`** Portfolio Construction, PCA, and Risk Sizing, [../math/rfc-0103-portfolio-construction-and-risk.md](../math/rfc-0103-portfolio-construction-and-risk.md).
- **`[MF-RFC-0301]`** Baseline ETF Strategies, [./rfc-0301-baseline-etf-strategies.md](./rfc-0301-baseline-etf-strategies.md).

## 7. Author's Address

**Quantitative Alpha Researcher (`alpha-researcher`)** — [`souls/alpha-researcher.md`](../../souls/alpha-researcher.md)
