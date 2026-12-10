```text
Micro-Fund Working Group                                   Quant Educator
Request for Comments: MF-RFC-0100                     Quant Micro-Fund
Category: Informational                                    December 2026
Status: Active
```

# Quantitative Trading Curriculum and the Discretionary-to-Quant Bridge

## Abstract

This memo introduces quantitative trading to an experienced long-term discretionary investor (+10% annualized 10-year return) who has never traded daily, practiced chart-pattern ("graph") trading, or built automated trading bots. It contrasts discretionary conviction with statistical edge, clarifies why quantitative finance differs fundamentally from subjective chart reading, and indexes the 10-level, 50-formula mathematical foundation adapted from `51bodila/quant-trading-math` `[QTMATH]`.

## Status of This Memo

This memo provides foundational educational and architectural reference material for the Quant Micro-Fund. All Desk Agents MUST follow its deterministic computation rule (Section 4).

## Copyright Notice

Copyright (c) 2026 Quant Micro-Fund Principal. Educational reference; not external financial advice.

## Table of Contents

1. [Introduction](#1-introduction)
   1.1. [Requirements Language](#11-requirements-language)
2. [Why Quant Trading Is Not "Graph Trading"](#2-why-quant-trading-is-not-graph-trading)
3. [Four Mental Shifts from Long-Term Investing to Quant Bots](#3-four-mental-shifts-from-long-term-investing-to-quant-bots)
4. [The Deterministic `qtmath` Rule for Agents and Code](#4-the-deterministic-qtmath-rule-for-agents-and-code)
5. [Master Map of the 10 Levels and 50 Formulas](#5-master-map-of-the-10-levels-and-50-formulas)
6. [Recommended Learning Sequence for the Principal](#6-recommended-learning-sequence-for-the-principal)
7. [Security and Capital Risk Considerations](#7-security-and-capital-risk-considerations)
8. [References](#8-references)
   8.1. [Normative References](#81-normative-references)
   8.2. [Informative References](#82-informative-references)
9. [Author's Address](#9-authors-address)

---

## 1. Introduction

Compounding a portfolio at +10% per year over a decade proves mastery of capital patience, business quality assessment, risk tolerance, and long-horizon conviction. Moving part of a portfolio into quantitative trading bots does **not** discard those instincts—it translates capital allocation into explicit probability distributions executed repeatedly by software.

### 1.1. Requirements Language

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in BCP 14 `[RFC2119]` `[RFC8174]`.

---

## 2. Why Quant Trading Is Not "Graph Trading"

Many newcomers equate short-term trading with "graph trading" (drawing support lines, triangles, or candlestick shapes on price charts by eye). You have not missed anything by skipping subjective chart trading:

1. **Subjective Charting Cannot Be Falsified**: Two chartists looking at the same price graph draw different lines and rationalize losses after the fact. Because rules are ambiguous, true expected value ($E[X]$) cannot be measured.
2. **Quantitative Trading Is Applied Statistics**: A quant bot never "looks at a chart." It ingests numerical series (returns, volumes, spreads, fundamentals, volatility, regime probabilities), formulates a mathematical hypothesis, tests whether the signal exceeds random noise out-of-sample, deducts realistic transaction friction, and sizes bets proportionally to statistical confidence.
3. **Where Visuals Actually Help**: Quants plot equity curves, residual distributions, autocorrelation decays, and volatility regimes—not to guess tomorrow's candle by eye, but to diagnose model breakdowns.

---

## 3. Four Mental Shifts from Long-Term Investing to Quant Bots

| Dimension | Long-Term Discretionary (+10% Decade Baseline) | Systematic Quantitative Bots |
|:---|:---|:---|
| **1. Source of Edge** | Deep conviction in 10–25 businesses compounding earnings over years; high signal per decision. | Small statistical edge (e.g., 52–55% hit rate or $R^2 \approx 0.01$) harvested across hundreds of independent trades (Law of Large Numbers). |
| **2. Friction Sensitivity** | Paying 5 bps of bid-ask spread once every 3 years is negligible (~0.017%/yr). | Paying 5 bps per round trip on a daily bot (252 turns/yr) leaks **12.6% per year**—enough to turn a great gross signal negative `[MF-RFC-0104]`. |
| **3. Non-Stationarity** | Great companies adapt; holding through noise usually rewards patience. | Statistical relationships decay or flip by regime; holding a broken mean-reversion spread causes catastrophic loss unless stationarity is tested `[MF-RFC-0102]`. |
| **4. Self-Deception Trap** | Narrative bias (falling in love with a story). | Overfitting / multiple-testing bias (running 50 backtests and mistaking the luckiest noise curve for skill) `[MF-RFC-0101]`. |

---

## 4. The Deterministic `qtmath` Rule for Agents and Code

Our mathematical curriculum and software core adopt `51bodila/quant-trading-math` (`qtmath`, 10 levels, 50 formulas, 148 unit-tested NumPy/SciPy functions, 205 passing tests) `[QTMATH]`:

1. **No Mental Arithmetic**: Desk Agents MUST NOT compute Sharpe t-statistics, Kelly fractions, VaR/ES, covariance shrinkage, option Greeks, impact costs, or Deflated Sharpe values in prose from memory. Agents MUST invoke the corresponding `qtmath` function and report both the output and the function name.
2. **Minimal Dependencies**: `qtmath` relies strictly on `numpy` and `scipy`, making it a deterministic, auditable mathematical kernel for our platform `[MF-RFC-0200]`.

---

## 5. Master Map of the 10 Levels and 50 Formulas

Rather than one giant textbook, the 10 levels of `[QTMATH]` are organized into four focused topical memos according to the question each answers in our micro-fund:

| Micro-Fund Memo | `qtmath` Submodule(s) | Core Question Answered | The Formulas Covered |
|:---|:---|:---|:---|
| **`[MF-RFC-0101]`** Uncertainty & Statistical Truth | `level01_probability` `level02_statistics` `level10_research_ml` | *Is this edge real, or are we fooling ourselves?* | **L1**: Bayes' rule, linearity of expectation, variance, total expectation, Poisson/geometric/normal/fat-tails.<br>**L2**: Standard error, Sharpe t-stat, OLS, correlation & $R^2$, multiple testing.<br>**L10**: Backtest biases (`lag=1`), purged walk-forward, Deflated Sharpe, Precision/Recall/F1, filtered HMM regimes. |
| **`[MF-RFC-0102]`** Time Series & Stochastic Paths | `level05_time_series` `level06_stochastic_calculus` | *Does the market have tradable memory, and how do random paths behave?* | **L5**: Log returns & $\sqrt{252}$, autocorrelation (momentum vs reversion), ADF stationarity, cointegration & half-life, GARCH(1,1).<br>**L6**: Random walk, Brownian motion $(dW)^2=dt$, GBM, Itô's lemma (volatility drag), martingales & gambler's ruin. |
| **`[MF-RFC-0103]`** Portfolio Construction & Risk | `level03_linear_algebra` `level04_calculus_optimization` `level08_portfolio_risk` | *How do assets move together, what is true alpha, and how much do we bet?* | **L3**: Covariance PSD, portfolio vol, PCA factors, condition number $\kappa$, Ledoit-Wolf shrinkage.<br>**L4**: Taylor approx, gradient descent stability, Lagrange/KKT, Markowitz error amplification, Jensen's inequality.<br>**L8**: CAPM, Fama-French 3-factor, Sharpe pitfalls, Kelly criterion, VaR/ES/Max Drawdown. |
| **`[MF-RFC-0104]`** Execution & Derivatives | `level09_microstructure` `level07_derivatives` | *Where does edge leak out in trading, and how is future volatility priced?* | **L9**: Mid & spread (bps), order-book imbalance & weighted mid, square-root impact, VWAP/TWAP/shortfall, Avellaneda-Stoikov.<br>**L7**: Black-Scholes, put-call parity, Greeks ($\Delta, \Gamma, \Theta, \nu$), implied vol smile, delta-hedged Gamma P&L. |

---

## 6. Recommended Learning Sequence for the Principal

Because you already understand portfolio compounding, you do not need to learn in freshman-textbook order. The `quant-educator` teaches in **practical capital-protection order**:

1. **Stage A — Truth Filter First (`[MF-RFC-0101]`)**: Learn how backtests lie, why 20 trials produce a 64% chance of a fake winner, and how Sharpe t-stats and purged walk-forward protect your wallet.
2. **Stage B — Bet Sizing & Alpha Attribution (`[MF-RFC-0103]`)**: Separate real bot alpha from plain market beta (`CAPM`/`Fama-French`), understand volatility drag ($\mu - \sigma^2/2$), and master Half-Kelly + Expected Shortfall.
3. **Stage C — Signal Mechanics (`[MF-RFC-0102]`)**: Understand momentum vs. mean reversion via autocorrelation, cointegration half-life, and GARCH volatility clustering.
4. **Stage D — Execution Friction & Optionality (`[MF-RFC-0104]`)**: Measure spread, square-root impact, and implementation shortfall during our multi-week live-data simulation soak; add options/volatility math only if/when trading derivatives.

At any time, you can ask `quant-educator` to run an interactive 1-on-1 Socratic check on any memo—walking through small hand-calculable numbers before inspecting bot outputs.

---

## 7. Security and Capital Risk Considerations

1. **Complexity Illusion**: Sophisticated stochastic calculus (`Level 6–7`) never rescues a strategy that fails elementary multiple-testing statistics (`Level 2` and `Level 10`) or execution spread arithmetic (`Level 9`). Simpler models with fewer free parameters out-survive over-parameterized ML models in live markets.
2. **Model Assumptions Failure**: Normal distribution formulas (68/95/99.7%) severely underestimate real market crash tails (`3-sigma+` days happen far more than 0.3% of the time). Risk sizing MUST assume fat tails `[MF-RFC-0103]`.

---

## 8. References

### 8.1. Normative References

- **`[RFC2119]`** Bradner, S., "Key words for use in RFCs to Indicate Requirement Levels", BCP 14, RFC 2119, March 1997.
- **`[RFC8174]`** Leiba, B., "Ambiguity of Uppercase vs Lowercase in RFC 2119 Key Words", BCP 14, RFC 8174, May 2017.
- **`[MF-RFC-0001]`** CIO Orchestrator, "Documentation Style, Context Budgets, and Agent Handover Standard", [../governance/rfc-0001-doc-and-handover-standard.md](../governance/rfc-0001-doc-and-handover-standard.md), December 2026.
- **`[MF-RFC-0002]`** CIO Orchestrator, "Micro-Fund Charter, Dual Mandate, and Capital Promotion Gates", [../governance/rfc-0002-micro-fund-charter-and-gates.md](../governance/rfc-0002-micro-fund-charter-and-gates.md), December 2026.
- **`[QTMATH]`** 51bodila, "quant-trading-math", GitHub Repository, https://github.com/51bodila/quant-trading-math.

### 8.2. Informative References

- **`[MF-RFC-0101]`** Quant Educator & Risk Sentinel, "Uncertainty, Statistical Significance, and Anti-Overfitting Math", [./rfc-0101-uncertainty-and-statistical-truth.md](./rfc-0101-uncertainty-and-statistical-truth.md), December 2026.
- **`[MF-RFC-0102]`** Alpha Researcher, "Time Series Memory, Volatility Clustering, and Stochastic Paths", [./rfc-0102-time-series-and-stochastic-paths.md](./rfc-0102-time-series-and-stochastic-paths.md), December 2026.
- **`[MF-RFC-0103]`** Risk Sentinel, "Portfolio Construction, Factor Attribution, and Risk Sizing", [./rfc-0103-portfolio-construction-and-risk.md](./rfc-0103-portfolio-construction-and-risk.md), December 2026.
- **`[MF-RFC-0104]`** Execution Trader, "Market Microstructure, Execution Costs, and Derivatives Pricing", [./rfc-0104-execution-and-derivatives.md](./rfc-0104-execution-and-derivatives.md), December 2026.
- **`[MF-RFC-0200]`** Systems Architect, "Micro-Fund Platform Architecture and Lifecycle Blueprint", [../architecture/rfc-0200-platform-lifecycle-blueprint.md](../architecture/rfc-0200-platform-lifecycle-blueprint.md), December 2026.

---

## 9. Author's Address

**Quant Educator & Principal Tutor (`quant-educator`)**  
SOUL Specification: [`souls/quant-educator.md`](../../souls/quant-educator.md)
