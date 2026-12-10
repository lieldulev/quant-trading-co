```text
Micro-Fund Working Group                    Quant Educator & Risk Sentinel
Request for Comments: MF-RFC-0101                     Quant Micro-Fund
Category: Informational                                    December 2026
Status: Active
```

# Uncertainty, Statistical Significance, and Anti-Overfitting Math

## Abstract

This memo specifies the mathematical foundations of **Probability (Level 1)**, **Statistics (Level 2)**, and **Research & Machine Learning Validation (Level 10)** from `[QTMATH]`. Together, these 15 formulas answer the single most important question before risking capital on a trading bot: *Is the observed edge statistically real, or are we fooling ourselves with noise, multiple testing, and look-ahead leakage?*

## Status of This Memo

This memo is an active educational and normative mathematical reference for Gate 1 and Gate 2 strategy reviews `[MF-RFC-0002]`.

## Copyright Notice

Copyright (c) 2026 Quant Micro-Fund Principal. Educational and internal operational reference.

## Table of Contents

1. [Introduction](#1-introduction)
   1.1. [Requirements Language](#11-requirements-language)
2. [Level 1: Probability — The Language of Uncertainty](#2-level-1-probability--the-language-of-uncertainty)
3. [Level 2: Statistics — Separating Signal from Noise](#3-level-2-statistics--separating-signal-from-noise)
4. [Level 10: Research & ML — The Art of Not Fooling Yourself](#4-level-10-research--ml--the-art-of-not-fooling-yourself)
5. [Principal Self-Check Intuition Anchor](#5-principal-self-check-intuition-anchor)
6. [Security and Capital Risk Considerations](#6-security-and-capital-risk-considerations)
7. [References](#7-references)
   7.1. [Normative References](#71-normative-references)
   7.2. [Informative References](#72-informative-references)
8. [Authors' Addresses](#8-authors-addresses)

---

## 1. Introduction

In long-term fundamental investing, you evaluate causal business moats. In quantitative trading, daily returns are ~95–99% random noise and ~1–5% signal. Without strict statistical hygiene, any modern computer can search thousands of rules and discover a historical backtest that looks spectacular purely by luck—and loses money the moment it goes live.

### 1.1. Requirements Language

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in BCP 14 `[RFC2119]` `[RFC8174]`.

---

## 2. Level 1: Probability — The Language of Uncertainty

Module: `qtmath.level01_probability` (`qm.probability`).

### 2.1. Bayes' Rule (`1.1`)

$$P(A \mid B) = \frac{P(B \mid A)\, P(A)}{P(B)}$$

- **Plain Meaning**: Update a prior belief when new market evidence arrives, accounting for base rates.
- **Where It Makes Money**: Updating the probability that the market entered a stressed regime after an unusual macro or volatility shock. If a regime shift has a 10% prior ($P(A)=0.10$), and a shock print occurs 80% of the time during real shifts ($P(B|A)=0.80$) versus 20% in calm markets ($P(B|\neg A)=0.20$), posterior odds jump to $0.08 / (0.08 + 0.18) = 30.8\%$.
- **`qtmath` Functions**: `bayes_rule(p_b_given_a, p_a, p_b)`, `bayes_posterior(prior, p_pos_given_a, p_pos_given_not_a)`.

### 2.2. Linearity of Expectation (`1.2`) & Total Expectation (`1.4`)

$$E[X + Y] = E[X] + E[Y], \qquad E[X] = \sum_y P(Y=y)\, E[X \mid Y=y]$$

- **Plain Meaning**: Expected book P&L equals the sum of each bot's or position's expected P&L **even when positions are correlated** (dependence affects *variance*, never the *sum of averages*). Total expectation prices a trade across regimes (e.g., 70% calm regime earning +10 and 30% stressed regime losing -20 yields $0.7(10) + 0.3(-20) = +1.0$).
- **`qtmath` Functions**: `expected_sum`, `expected_portfolio_pnl`, `total_expectation`, `expected_trials_until_success` ($1/p$).

### 2.3. Variance of Sums (`1.3`) & Key Distributions (`1.5`)

$$\mathrm{Var}(X) = E[X^2] - (E[X])^2, \qquad \mathrm{Var}(X+Y) = \mathrm{Var}(X) + \mathrm{Var}(Y) + 2\,\mathrm{Cov}(X,Y)$$

- **Plain Meaning**: Diversification works solely because $\mathrm{Cov}(X,Y)$ can be small or negative: two 20%-vol assets with correlation $0.5$ held 50/50 drop to **17.3% portfolio vol** (and 14.1% if uncorrelated).
- **Distributions in Markets**: Geometric ($E=1/p$) models wait times; Poisson ($P(k) = \lambda^k e^{-\lambda}/k!$) models order arrivals per second; Normal ($68.3\% / 95.4\% / 99.7\%$ within $1/2/3\sigma$) is a convenient baseline, **but real market returns exhibit much fatter tails**.
- **`qtmath` Functions**: `variance`, `variance_of_sum`, `geometric_pmf`, `poisson_pmf`, `poisson_cdf`, `normal_coverage`, `coupon_collector_expectation`.

---

## 3. Level 2: Statistics — Separating Signal from Noise

Module: `qtmath.level02_statistics` (`qm.statistics`).

### 3.1. Standard Error of the Mean (`2.1`)

$$SE = \frac{\sigma}{\sqrt{n}}$$

- **Where It Makes Money**: Tells you whether a bot's average profit per trade is genuinely above zero. If a bot averages $+0.20\%$ per trade with single-trade volatility $\sigma = 2.0\%$ over $n = 100$ trades, $SE = 2.0\% / \sqrt{100} = 0.20\%$—the mean is only $1\times SE$ above zero (indistinguishable from luck!). Because $SE \propto 1/\sqrt{n}$, halving uncertainty requires **$4\times$ more trades**.
- **`qtmath` Functions**: `standard_error(sigma, n)`, `sample_standard_error(x)`, `required_sample_size(sigma, target_se)`.

### 3.2. t-Statistic of a Sharpe Ratio (`2.2`)

$$t \approx SR \times \sqrt{T}$$

- **Rule**: $SR$ and $T$ MUST share identical time units (annual Sharpe with years, or monthly Sharpe with months). A common minimum bar for single-test statistical significance is $|t| > 2.0$.
- **Worked Reality Check**:
  - Monthly $SR = 0.20$ over $T = 36$ months gives $t = 0.20 \times 6 = 1.20$ (**NOT significant**).
  - Annual $SR = 1.0$ requires $T = 4$ full years just to reach borderline $t = 1.0 \times \sqrt{4} = 2.0$; an annual $SR = 0.5$ needs **16 years** to reach $t = 2.0$!
- **`qtmath` Functions**: `sharpe_t_stat(sharpe, periods)`, `sharpe_p_value(sharpe, periods)`, `periods_for_t_stat(sharpe, t_target=2.0)`.

### 3.3. OLS Regression (`2.3`) & Correlation / $R^2$ (`2.4`)

$$\beta = (X^\top X)^{-1} X^\top y \quad \Big(\text{1-D: } \beta = \frac{\mathrm{Cov}(x,y)}{\mathrm{Var}(x)}\Big), \qquad \rho = \frac{\mathrm{Cov}(X,Y)}{\sigma_X \sigma_Y}, \qquad R^2 = 1 - \frac{SS_{\text{res}}}{SS_{\text{tot}}}$$

- **Where It Makes Money**: Computing hedge ratios, factor exposures, and linear signal weights. Crucially, unlike engineering science where $R^2 < 0.80$ looks poor, in liquid markets a daily predictive **$R^2 = 0.01$ ($\rho = 0.10$) is a massive, repeatable fortune** if verified out-of-sample across enough trades with low costs. Conversely, $\rho = 0$ only rules out *linear* links (e.g., symmetric $X$ has $\mathrm{Corr}(X, X^2) = 0$ even though $X^2$ is 100% determined by $X$).
- **`qtmath` Functions**: `ols_beta`, `ols_beta_one_variable`, `ols_fit`, `correlation`, `r_squared`.

### 3.4. The Multiple Testing Trap (`2.5`)

$$P(\ge 1 \text{ false win}) = 1 - (1 - \alpha)^N$$

- **Where It Saves Your Capital**: If you or an AI agent test $N = 20$ random strategy variations at a standard $\alpha = 5\%$ significance threshold, the probability of finding at least one "statistically significant" fake winner is $1 - 0.95^{20} = \mathbf{64.2\%}$.
- **`qtmath` Functions**: `prob_at_least_one_false_win(n_tests, alpha=0.05)`, `bonferroni_alpha(alpha, n_tests)` ($\alpha/N$), `tests_for_false_win_prob`, `expected_false_wins`.

---

## 4. Level 10: Research & ML — The Art of Not Fooling Yourself

Module: `qtmath.level10_research_ml` (`qm.research`). Level 10 is the gatekeeper deciding whether anything built in Levels 1–9 survives contact with reality.

### 4.1. The Four Fatal Backtest Biases (`10.1`)

$$\text{Signal computed at close } t \;\longrightarrow\; \text{Position entered at } t + 1$$

1. **Look-Ahead Bias**: Acting on bar $t$'s close using bar $t$'s close to compute the signal (`lag=0`). On pure random noise ($\sigma=1\%$), trading `sign(r_t)` at `lag=0` prints a fake $+0.80\%$ per bar; at honest `lag=1`, it drops to $0.00\%$. Backtests MUST enforce `lag >= 1`.
2. **Survivorship Bias**: Testing only stocks/tokens still listed today omits bankrupt/delisted losers (e.g., two survivors at $+10\%, +6\%$ vs. two dead assets at $-50\%, -30\%$ overstates average return by **24 percentage points**).
3. **Data Snooping**: Tuning parameters on the whole dataset and keeping the winner (corrected via Section 4.3).
4. **Missing Microstructure Costs**: Ignoring bid-ask spread, fees, and impact `[MF-RFC-0104]`.
- **`qtmath` Functions**: `lag_signal(signal, lag=1)`, `strategy_returns(signal, asset_returns, cost=0.0, lag=1)`, `survivorship_bias(returns, survived)`.

### 4.2. Purged Walk-Forward Validation (`10.2`)

$$\text{Train } [0 \dots t - \text{purge}) \;\longrightarrow\; \text{Test } [t \dots t + k) \;\longrightarrow\; \text{Roll forward by } k$$

- **Normative Rule**: Shuffled $k$-fold cross-validation MUST NOT be used on financial time series because shuffling leaks future market states and overlapping autocorrelated labels into training folds. All ML/parametric fits MUST use rolling or expanding walk-forward splits with `purge` removing training rows whose forward-looking labels overlap the test window.
- **`qtmath` Function**: `walk_forward_splits(n, train_size, test_size, purge=0, expanding=False)`.

### 4.3. Deflated Sharpe Ratio (`10.3`)

$$SR_0 = \sigma_{SR}\left[(1-\gamma)\,\Phi^{-1}\!\left(1-\frac{1}{N}\right) + \gamma\,\Phi^{-1}\!\left(1-\frac{1}{Ne}\right)\right]$$

where $\gamma \approx 0.5772$ (Euler-Mascheroni constant) and $N$ is the **honest total count of strategies/parameter sets tried**.
- **Where It Saves Your Capital**: If our research agent tries $N = 50$ worthless random strategies whose Sharpe estimates vary with $\sigma_{SR} = 0.5$, the luckiest strategy is *expected* to show a Sharpe of **$SR_0 = 1.14$** ($1.27$ for $N = 100$). Any candidate below $SR_0$ is indistinguishable from selection bias! Deflated Sharpe computes the probability that the candidate's true Sharpe exceeds $SR_0$, adjusting for return skewness and fat-tailed kurtosis.
- **`qtmath` Functions**: `expected_max_sharpe(n_trials, sr_std)`, `probabilistic_sharpe_ratio(sr, sr_benchmark, n_obs, skew=0.0, kurtosis=3.0)`, `deflated_sharpe_ratio(sr, n_trials, sr_std, n_obs, skew=0.0, kurtosis=3.0)`.

### 4.4. Meta-Labeling Classification Metrics (`10.4`)

$$P = \frac{TP}{TP + FP}, \qquad R = \frac{TP}{TP + FN}, \qquad F_1 = \frac{2PR}{P + R}$$

- **Where It Makes Money**: Evaluating secondary ML filters ("meta-labels") that decide whether to *take* or *skip* a primary signal's trade. Raw accuracy is useless on imbalanced events (a model saying "never trade" when 1% of bars are winners achieves 99% accuracy and \$0 profit). Precision measures win rate on taken trades; Recall measures share of true winners captured.
- **`qtmath` Functions**: `precision`, `recall`, `f1_score`, `classification_metrics`.

### 4.5. Hidden Markov Regime Models Without Look-Ahead (`10.5`)

$$P(s_t = j \mid s_{t-1} = i) = A_{ij}, \qquad \text{Expected stay in state } i = \frac{1}{1 - A_{ii}}$$

- **Where It Makes Money**: Inferring latent market regimes (e.g., low-vol trending vs. high-vol crisis) to toggle bots on or off.
- **Anti-Leakage Invariant**: Bots MUST use **filtered** state probabilities $P(s_t \mid r_1 \dots r_t)$ via forward Bayesian recursion (`hmm_filter`), fitted strictly on historical training windows (`fit_gaussian_hmm`), and traded at $t+1$. Smoothed or Viterbi-decoded regime labels use future returns ($r_{t+1 \dots T}$) and are strictly forbidden in trading signals.
- **`qtmath` Functions**: `stationary_distribution(P)`, `expected_duration(P)`, `hmm_filter(returns, P, means, stds)`, `fit_gaussian_hmm(returns, n_states=2)`.

---

## 5. Principal Self-Check Intuition Anchor

Before reviewing our first bot backtest, verify these three rules of thumb:
1. A Sharpe of `1.0` over 1 year has $t = 1.0$—statistically weak unless backed by strong structural logic and high trade count.
2. Testing 50 parameter combinations raises the pure-luck Sharpe bar to ~`1.14` (`expected_max_sharpe(50, 0.5)`).
3. If shifting execution by 1 bar (`lag=1`) destroys a backtest, the profit was 100% look-ahead illusion.

---

## 6. Security and Capital Risk Considerations

1. **Unlogged Researcher Trials**: If an AI researcher runs 200 parameter sweeps in scratch scripts and only reports the winning configuration ($N=1$), `deflated_sharpe_ratio` is defeated. Our platform MUST log every backtest execution automatically into an append-only trial ledger `[MF-RFC-0200]`.
2. **Data Vendor Restatements**: Macroeconomic prints and corporate fundamentals are revised weeks after initial release; backtesting on revised values rather than point-in-time release snapshots introduces silent look-ahead bias.

---

## 7. References

### 7.1. Normative References

- **`[RFC2119]`** Bradner, S., "Key words for use in RFCs to Indicate Requirement Levels", BCP 14, RFC 2119, March 1997.
- **`[RFC8174]`** Leiba, B., "Ambiguity of Uppercase vs Lowercase in RFC 2119 Key Words", BCP 14, RFC 8174, May 2017.
- **`[MF-RFC-0002]`** CIO Orchestrator, "Micro-Fund Charter, Dual Mandate, and Capital Promotion Gates", [../governance/rfc-0002-micro-fund-charter-and-gates.md](../governance/rfc-0002-micro-fund-charter-and-gates.md), December 2026.
- **`[QTMATH]`** 51bodila, "quant-trading-math (`level01_probability`, `level02_statistics`, `level10_research_ml`)", GitHub Repository, https://github.com/51bodila/quant-trading-math.

### 7.2. Informative References

- **`[MF-RFC-0100]`** Quant Educator, "Quantitative Trading Curriculum and the Discretionary-to-Quant Bridge", [./rfc-0100-curriculum-and-discretionary-bridge.md](./rfc-0100-curriculum-and-discretionary-bridge.md), December 2026.
- **`[MF-RFC-0104]`** Execution Trader, "Market Microstructure, Execution Costs, and Derivatives Pricing", [./rfc-0104-execution-and-derivatives.md](./rfc-0104-execution-and-derivatives.md), December 2026.
- **`[MF-RFC-0200]`** Systems Architect, "Micro-Fund Platform Architecture and Lifecycle Blueprint", [../architecture/rfc-0200-platform-lifecycle-blueprint.md](../architecture/rfc-0200-platform-lifecycle-blueprint.md), December 2026.

---

## 8. Authors' Addresses

**Quant Educator (`quant-educator`)** — [`souls/quant-educator.md`](../../souls/quant-educator.md)  
**Chief Risk & Validation Officer (`risk-sentinel`)** — [`souls/risk-sentinel.md`](../../souls/risk-sentinel.md)
