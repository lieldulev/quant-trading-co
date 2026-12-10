```text
Micro-Fund Working Group                                Alpha Researcher
Request for Comments: MF-RFC-0102                     Quant Micro-Fund
Category: Informational                                    December 2026
Status: Active
```

# Time Series Memory, Volatility Clustering, and Stochastic Paths

## Abstract

This memo covers **Time Series Analysis (Level 5)** and **Stochastic Calculus (Level 6)** from `[QTMATH]`. These 10 formulas explain how financial prices evolve through time, how to classify markets into momentum versus mean-reversion regimes, why raw price levels cannot be traded for mean reversion without stationarity/cointegration tests, how volatility clusters (`GARCH`), where compounding volatility drag comes from (`Itô's Lemma`), and why doubling-down ("Martingale") bots face mathematical ruin.

## Status of This Memo

This memo serves as an active educational and research specification for signal generation and Monte Carlo path modeling within the Quant Micro-Fund.

## Copyright Notice

Copyright (c) 2026 Quant Micro-Fund Principal. Educational and internal operational reference.

## Table of Contents

1. [Introduction](#1-introduction)
   1.1. [Requirements Language](#11-requirements-language)
2. [Level 5: Time Series — When Markets Have Memory](#2-level-5-time-series--when-markets-have-memory)
3. [Level 6: Stochastic Calculus — The Math of Random Paths](#3-level-6-stochastic-calculus--the-math-of-random-paths)
4. [Principal Self-Check Intuition Anchor](#4-principal-self-check-intuition-anchor)
5. [Security and Capital Risk Considerations](#5-security-and-capital-risk-considerations)
6. [References](#6-references)
   6.1. [Normative References](#61-normative-references)
   6.2. [Informative References](#62-informative-references)
7. [Author's Address](#7-authors-address)

---

## 1. Introduction

A discretionary investor thinks in multi-year business value trajectories. A quantitative bot operates on discrete or continuous price paths $P_t$. Understanding which properties of $P_t$ wander without bound (random walks) and which snap back or cluster (stationary spreads and conditional volatility) separates durable systematic strategies from catastrophic blow-ups.

### 1.1. Requirements Language

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in BCP 14 `[RFC2119]` `[RFC8174]`.

---

## 2. Level 5: Time Series — When Markets Have Memory

Module: `qtmath.level05_time_series` (`qm.time_series`).

### 2.1. Log Returns and $\sqrt{252}$ Volatility Scaling (`5.1`)

$$r_t = \ln\!\left(\frac{P_t}{P_{t-1}}\right), \qquad \sigma_{\text{yr}} = \sigma_{\text{day}}\sqrt{252}$$

- **Why Log Returns**: Simple returns ($P_t/P_{t-1} - 1$) multiply across time and are asymmetric ($+10\%$ followed by $-9.09\%$ returns to start). Log returns **add** cleanly across time ($\sum r_t = \ln(P_T/P_0)$). Note that across *assets* in a single period, portfolio return is still the weighted sum of *simple* returns.
- **Annualizing Risk**: Because independent variances add linearly with time ($252$ trading days), standard deviation grows with $\sqrt{252} \approx 15.8745$. A stock or bot with $1\%$ daily volatility has **$15.9\%$ annual volatility**. (For 24/7 crypto markets, `periods=365`).
- **`qtmath` Functions**: `log_returns`, `simple_returns`, `annualize_vol(sigma_daily, periods=252)`, `deannualize_vol`.

### 2.2. Autocorrelation: Momentum vs. Mean Reversion (`5.2`)

$$\rho_k = \mathrm{Corr}(r_t, r_{t-k})$$

- **Where It Makes Money**: Selects the strategy archetype for an asset and timeframe:
  - **$\rho_1 > 0$ (Positive serial correlation)**: Moves tend to persist $\rightarrow$ **Trend-following / Momentum**.
  - **$\rho_1 < 0$ (Negative serial correlation)**: Moves tend to snap back $\rightarrow$ **Mean Reversion / Fade**. (Caution: at ultra-short tick scales, negative $\rho_1$ is often just buyers and sellers alternating across the bid-ask spread—"bid-ask bounce"—which disappears once you pay the spread!).
- **`qtmath` Functions**: `autocorrelation(x, lag=1)`, `acf(x, nlags=10)`.

### 2.3. Stationarity and the Augmented Dickey-Fuller (ADF) Test (`5.3`)

$$\Delta y_t = \alpha + \gamma y_{t-1} + \sum_{i=1}^{p} \phi_i \Delta y_{t-i} + \varepsilon_t$$

- **Plain Meaning**: Raw asset prices are **non-stationary** ($\gamma \approx 0$): they have no fixed mean to revert to. Only a series that rejects $\gamma = 0$ (ADF $t$-stat more negative than the $5\%$ critical value of $-2.86$) has a statistical restoring force pulling it back to equilibrium.
- **Normative Rule**: Mean-reversion bots MUST NOT trade raw single-asset price levels; they MUST verify stationarity (`adf_test(series)["stationary_5pct"] == True`) on a constructed spread or demeaned signal on out-of-sample rolling windows.
- **`qtmath` Functions**: `adf_statistic(y, lags=0)`, `adf_test(y, lags=0)`.

### 2.4. Cointegration and Mean-Reversion Half-Life (`5.4`)

$$s_t = \ln A_t - \beta \ln B_t, \qquad \Delta s_t = \lambda s_{t-1} + c + \varepsilon_t, \qquad t_{1/2} = -\frac{\ln 2}{\lambda}$$

- **Correlation vs. Cointegration**: High return *correlation* only says two stocks often move up and down on the same day—they can still drift permanently apart over months. *Cointegration* means a linear combination of their log price levels ($s_t$) is stationary: their tether stretches and snaps back.
- **Where Half-Life Pays**: Sets the bot's holding horizon and timeout stop. If $\lambda = -0.05$ ($5\%$ of the gap closes per day), the expected time to close half the divergence is $t_{1/2} = \ln(2)/0.05 \approx \mathbf{13.9\text{ days}}$—meaning it is a multi-week swing trade, not an intraday scalp.
- **`qtmath` Functions**: `hedge_ratio`, `spread`, `mean_reversion_speed`, `half_life`, `half_life_from_series`.

### 2.5. GARCH(1,1) Volatility Clustering (`5.5`)

$$\sigma_t^2 = \omega + \alpha \varepsilon_{t-1}^2 + \beta \sigma_{t-1}^2, \qquad \bar{\sigma}^2 = \frac{\omega}{1 - \alpha - \beta} \quad (\alpha + \beta < 1)$$

- **Where It Makes Money**: Return *direction* is near-unpredictable, but return *magnitude* (volatility) clusters strongly—calm days follow calm days; panic days trigger margin calls and more panic days. With $\omega = 0.00001, \alpha = 0.08, \beta = 0.90$, long-run daily vol is $\sqrt{0.00001 / 0.02} = 2.24\%$. When yesterday's shock $\varepsilon_{t-1}$ spikes $\sigma_t$ above $2.24\%$, our risk engine scales position sizes *down* automatically so dollar risk stays constant.
- **`qtmath` Functions**: `garch_next_variance`, `garch_long_run_variance`, `garch_variance_path`, `garch_forecast`, `garch_neg_loglik`.

---

## 3. Level 6: Stochastic Calculus — The Math of Random Paths

Module: `qtmath.level06_stochastic_calculus` (`qm.stochastic`).

### 3.1. Random Walks (`6.1`) & Brownian Motion (`6.2`)

$$\mathrm{Var}(S_t - S_0) = t\sigma^2, \qquad W_t \sim \mathcal{N}(0, t), \qquad (dW)^2 = dt$$

- **Plain Meaning**: Uncertainty spreads with $\sqrt{t}$ ($100$ fair $\pm 1$ steps typically land $\sqrt{100} = 10$ units from start; doubling typical distance takes $400$ steps). In continuous Brownian motion, increments have size $\sqrt{dt}$, so squared increments $(dW)^2$ sum to $t$ (quadratic variation), not $0$ as in smooth textbook calculus.
- **`qtmath` Functions**: `random_walk_variance`, `random_walk_typical_distance`, `simulate_random_walk`, `brownian_increments`, `simulate_brownian_motion`, `quadratic_variation`.

### 3.2. Geometric Brownian Motion (`6.3`) & Itô's Lemma (`6.4`)

$$dS = \mu S\,dt + \sigma S\,dW \implies S_t = S_0 \exp\!\Big(\big(\mu - \tfrac{1}{2}\sigma^2\big)t + \sigma W_t\Big)$$

$$df = \Big(f_t + \mu_X f_x + \tfrac{1}{2}\sigma_X^2 f_{xx}\Big)dt + \sigma_X f_x\,dW$$

- **Where It Connects to Your Portfolio**: Applying Itô's chain rule to $f(S) = \ln S$ introduces the extra $-\frac{1}{2}\sigma^2$ curvature term (**volatility drag**). An asset or bot with $10\%$ arithmetic average return ($\mu = 0.10$) and $20\%$ volatility ($\sigma = 0.20$) compounds at only $0.10 - 0.20^2/2 = \mathbf{8.0\%}$ median log growth (`S_1 = 108.33` at $W_1=0$, even though the skewed arithmetic mean is $100 e^{0.10} = 110.52$). Cutting portfolio volatility without sacrificing $\mu$ directly raises compounded wealth!
- **`qtmath` Functions**: `gbm_terminal_price`, `gbm_expected_price`, `simulate_gbm`, `gbm_log_drift`, `volatility_drag`, `ito_drift`, `ito_diffusion`, `ito_log_drift`.

### 3.3. Martingales and Gambler's Ruin (`6.5`)

$$E[X_{t+1} \mid \mathcal{F}_t] = X_t, \qquad P(\text{hit } N \text{ before } 0 \text{ on fair coin}) = \frac{i}{N}$$

- **Why "Martingale Doubling Bots" Always Blow Up**: Many retail bots hide bad signals by doubling position size after every loss ($1, 2, 4, 8 \dots 512$) so the first rebound recovers $+1$. With bankroll \$1,023, you win \$1 with probability $1023/1024$ and lose \$1,023 on 10 straight losses ($1/1024$): expected value is still **exactly zero** before fees (and negative after fees), trading frequent tiny wins for guaranteed eventual wipeout. No sizing trick can manufacture positive expectation out of a zero-edge signal `[MF-RFC-0002, Section 5]`.
- **`qtmath` Functions**: `gamblers_ruin_win_probability`, `gamblers_ruin_unfair`, `simulate_gamblers_ruin`, `doubling_strategy_ruin_probability`.

---

## 4. Principal Self-Check Intuition Anchor

1. **Cointegration $\neq$ Correlation**: Never trade a pairs spread unless `adf_test` confirms stationarity and `half_life` matches our capital holding horizon.
2. **Volatility Drag**: $+50\%$ followed by $-50\%$ has a $0\%$ arithmetic average return, yet leaves you **down $-25\%$**. Volatility control is a compounding engine.
3. **Sizing Cannot Create Alpha**: Sizing shapes risk and growth *after* an edge exists; on a fair or negative game, fancy bet progression only hides tail ruin.

---

## 5. Security and Capital Risk Considerations

1. **Cointegration Breakdown (Structural Breaks)**: Two cointegrated stocks can permanently decouple due to M&A, regulatory action, or balance-sheet impairment. Every mean-reversion bot MUST pair its statistical entry with a hard structural stop-loss and time-stop (e.g., $2\text{--}3\times$ `half_life`).
2. **GBM Underestimates Jump Risk**: GBM generates continuous log-normal paths that never gap discontinuously overnight. Stress tests MUST inject historical crash jumps alongside GBM Monte Carlo paths.

---

## 6. References

### 6.1. Normative References

- **`[RFC2119]`** Bradner, S., "Key words for use in RFCs to Indicate Requirement Levels", BCP 14, RFC 2119, March 1997.
- **`[RFC8174]`** Leiba, B., "Ambiguity of Uppercase vs Lowercase in RFC 2119 Key Words", BCP 14, RFC 8174, May 2017.
- **`[MF-RFC-0002]`** CIO Orchestrator, "Micro-Fund Charter, Dual Mandate, and Capital Promotion Gates", [../governance/rfc-0002-micro-fund-charter-and-gates.md](../governance/rfc-0002-micro-fund-charter-and-gates.md), December 2026.
- **`[QTMATH]`** 51bodila, "quant-trading-math (`level05_time_series`, `level06_stochastic_calculus`)", GitHub Repository, https://github.com/51bodila/quant-trading-math.

### 6.2. Informative References

- **`[MF-RFC-0100]`** Quant Educator, "Quantitative Trading Curriculum and the Discretionary-to-Quant Bridge", [./rfc-0100-curriculum-and-discretionary-bridge.md](./rfc-0100-curriculum-and-discretionary-bridge.md), December 2026.
- **`[MF-RFC-0103]`** Risk Sentinel, "Portfolio Construction, Factor Attribution, and Risk Sizing", [./rfc-0103-portfolio-construction-and-risk.md](./rfc-0103-portfolio-construction-and-risk.md), December 2026.

---

## 7. Author's Address

**Quantitative Alpha Researcher (`alpha-researcher`)**  
SOUL Specification: [`souls/alpha-researcher.md`](../../souls/alpha-researcher.md)
