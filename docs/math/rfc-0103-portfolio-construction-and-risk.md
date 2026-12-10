```text
Micro-Fund Working Group                                   Risk Sentinel
Request for Comments: MF-RFC-0103                     Quant Micro-Fund
Category: Informational                                    December 2026
Status: Active
```

# Portfolio Construction, Factor Attribution, and Risk Sizing

## Abstract

This memo specifies **Linear Algebra (Level 3)**, **Calculus & Optimization (Level 4)**, and **Portfolio & Risk Management (Level 8)** from `[QTMATH]`. These 15 formulas govern how multiple bots and positions interact (`covariance`, `PCA`, `Ledoit-Wolf shrinkage`), why naive portfolio optimizers blow up on noisy estimates (`condition number`), how to separate genuine bot alpha from plain market/factor tilts (`CAPM`, `Fama-French`), how much capital to bet (`Fractional Kelly`), and how to bound bad-day tail losses (`VaR`, `Expected Shortfall`, `Max Drawdown`).

## Status of This Memo

This memo is an active educational and normative risk specification for Gate 2 audits and live portfolio sizing `[MF-RFC-0002]`.

## Copyright Notice

Copyright (c) 2026 Quant Micro-Fund Principal. Educational and internal operational reference.

## Table of Contents

1. [Introduction](#1-introduction)
   1.1. [Requirements Language](#11-requirements-language)
2. [Level 3: Linear Algebra — How Everything Moves Together](#2-level-3-linear-algebra--how-everything-moves-together)
3. [Level 4: Calculus & Optimization — Finding Stable Decisions](#3-level-4-calculus--optimization--finding-stable-decisions)
4. [Level 8: Portfolio & Risk — Attribution, Sizing, and Loss Limits](#4-level-8-portfolio--risk--attribution-sizing-and-loss-limits)
5. [Principal Self-Check Intuition Anchor](#5-principal-self-check-intuition-anchor)
6. [Security and Capital Risk Considerations](#6-security-and-capital-risk-considerations)
7. [References](#7-references)
   7.1. [Normative References](#71-normative-references)
   7.2. [Informative References](#72-informative-references)
8. [Author's Address](#8-authors-address)

---

## 1. Introduction

Generating signals is only half of quantitative trading. Many funds with real signals still lose money because they (1) feed noisy covariance matrices into raw Markowitz optimizers that take massive offsetting bets on estimation noise, (2) over-bet full Kelly into an overestimated edge, or (3) pay bot transaction fees merely to replicate cheap `SPY` or value/small-cap factor beta.

### 1.1. Requirements Language

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "NOT RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in BCP 14 `[RFC2119]` `[RFC8174]`.

---

## 2. Level 3: Linear Algebra — How Everything Moves Together

Module: `qtmath.level03_linear_algebra` (`qm.linear_algebra`).

### 2.1. Covariance Matrix (`3.1`) & Portfolio Variance (`3.2`)

$$\Sigma_{ij} = \mathrm{Cov}(r_i, r_j), \qquad \sigma_p^2 = w^\top \Sigma w \ge 0$$

- **Positive Semi-Definite (PSD) Invariant**: Because portfolio variance $w^\top \Sigma w$ can never be negative for any weight vector $w$, all eigenvalues of $\Sigma$ MUST be $\ge 0$. Any asset added with correlation $\rho < 1$ reduces risk relative to the weighted sum of standalone volatilities (e.g., two $20\%$-vol assets at $\rho = 0.5$ held 50/50 yield $\sqrt{0.03} = 17.3\%$ vol).
- **`qtmath` Functions**: `covariance_matrix`, `covariance_from_vols_corr`, `is_positive_semidefinite`, `portfolio_variance`, `portfolio_volatility`, `two_asset_volatility`.

### 2.2. Eigenvalues and Principal Component Analysis — PCA (`3.3`)

$$\Sigma = Q \Lambda Q^\top, \qquad \text{share}_k = \frac{\lambda_k}{\sum_i \lambda_i}$$

- **Where It Makes Money**: Extracts the few hidden risk drivers behind dozens of positions. Across 10 stocks with pairwise correlation $0.5$, the top eigenvalue $\lambda_1 = 1 + 9(0.5) = 5.5$ out of trace $10$—meaning **55% of all variance is a single "market" factor** (equal-sign loadings). In bond yields, the top 3 components capture level, slope, and curvature. Bots can hedge out PC1 to isolate pure relative-value alpha.
- **`qtmath` Functions**: `eigen_decomposition`, `pca_explained_variance`, `pca_components`.

### 2.3. Condition Number (`3.4`) & Ledoit-Wolf Shrinkage (`3.5`)

$$\kappa = \frac{\lambda_{\max}}{\lambda_{\min}}, \qquad \hat{\Sigma} = \delta F + (1 - \delta) S$$

- **Why Raw Optimizers Explode**: Inverting $\Sigma$ multiplies input estimation noise by up to $\kappa$. Two assets at $\rho = 0.99$ have $\lambda_{\max} = 1.99, \lambda_{\min} = 0.01 \implies \kappa = 199$ (a $1\%$ data error causes ~199% weight swings!). With $N = 500$ assets and $T = 250$ days, rank is at most $249$, making $\Sigma$ non-invertible ($\kappa = \infty$).
- **Normative Fix (Shrinkage)**: Before optimization, our risk engine MUST regularize sample covariance $S$ toward a structured low-variance target $F$ (scaled identity or constant correlation) using Ledoit-Wolf shrinkage intensity $\delta \in [0, 1]$, trading tiny bias for massive variance reduction.
- **`qtmath` Functions**: `condition_number`, `min_variance_weights`, `scaled_identity_target`, `constant_correlation_target`, `shrink_covariance`, `ledoit_wolf_intensity`, `ledoit_wolf_covariance`.

---

## 3. Level 4: Calculus & Optimization — Finding Stable Decisions

Module: `qtmath.level04_calculus_optimization` (`qm.optimization`).

### 3.1. Taylor Expansion (`4.1`), Gradient Descent (`4.2`), and Lagrange / KKT (`4.3`)

$$f(x+h) \approx f(x) + f'(x)h + \tfrac{1}{2}f''(x)h^2, \qquad \theta \leftarrow \theta - \eta \nabla L(\theta), \qquad \nabla f = \lambda \nabla g$$

- **Practical Uses**:
  - **Taylor**: Fast local P&L attribution (Option P&L $\approx \Delta\,dS + \frac{1}{2}\Gamma\,dS^2 + \Theta\,dt$).
  - **Gradient Descent Stability**: Converges on quadratic curvature $c$ only when $0 < \eta < 2/c$; too large a learning rate overshoots and diverges.
  - **Lagrange / KKT**: Optimizes portfolio return subject to linear budget, dollar-neutrality, or sector-neutrality constraints ($Ax = b$).
- **`qtmath` Functions**: `taylor_approx`, `sqrt_taylor`, `option_pnl_taylor`, `gradient_descent`, `gd_converges`, `max_stable_learning_rate`, `lagrange_max_product`, `equality_constrained_quadratic`.

### 3.2. Mean-Variance Weights (`4.4`) & Convexity / Jensen's Inequality (`4.5`)

$$w^* = \frac{1}{\gamma}\Sigma^{-1}\mu, \qquad E[f(X)] \ge f(E[X]) \;\; (\text{convex } f), \qquad g \approx \mu - \tfrac{1}{2}\sigma^2$$

- **The Markowitz Error-Maximization Trap**: Multiplying noisy expected returns $\mu$ by unshrunk $\Sigma^{-1}$ causes dramatic instability (two correlated assets at $\rho = 0.99, \sigma = 20\%$ shift weights from `[1.26, 1.26]` to `[0.01, 2.51]` when one asset's $\mu$ nudges from $10.0\%$ to $10.1\%$). Always apply Ledoit-Wolf shrinkage + position caps.
- **Convexity & Volatility Drag**: Compounded return is concave, so variance drags geometric growth down by $\sigma^2/2$ (`volatility_drag_growth(0.10, 0.20) == 0.08`).
- **`qtmath` Functions**: `mean_variance_weights`, `mean_variance_weights_budget`, `volatility_drag_growth`, `jensen_gap`, `round_trip_return`.

---

## 4. Level 8: Portfolio & Risk — Attribution, Sizing, and Loss Limits

Module: `qtmath.level08_portfolio_risk` (`qm.risk`).

### 4.1. CAPM (`8.1`) & Fama-French 3-Factor Attribution (`8.2`)

$$E[R_i] = r_f + \beta_i(E[R_m] - r_f), \qquad R_i - r_f = \alpha + b\,\mathrm{MKT} + s\,\mathrm{SMB} + h\,\mathrm{HML} + \varepsilon$$

- **Protecting Your +10% Baseline**: Suppose $r_f = 3\%$, market returns $8\%$, and a bot runs $\beta = 1.5$ to earn $12\%$. CAPM expected return is $3\% + 1.5(5\%) = 10.5\%$, so true $\alpha$ is only **$1.5\%$** (the rest was leveraged market exposure you could hold passively without bot friction!). Fama-French checks further whether apparent alpha is merely a small-cap (`SMB`) or value (`HML`) tilt.
- **`qtmath` Functions**: `beta`, `capm_expected_return`, `alpha`, `ols_factor_loadings`, `fama_french_expected_excess`.

### 4.2. Sharpe Ratio and Its Blind Spot (`8.3`)

$$SR = \frac{\bar{R} - r_f}{\sigma}, \qquad SR_{\text{yr}} = SR_{\text{day}}\sqrt{252}$$

- **Where It Misleads**: Daily $SR = 0.10$ annualizes to $1.59$. However, Sharpe looks ONLY at mean and standard deviation—ignoring negative skewness and fat tails. Selling crash insurance prints a smooth high Sharpe right up until a single tail event wipes out years of gains.
- **`qtmath` Functions**: `sharpe_ratio`, `annualize_sharpe`.

### 4.3. Kelly Criterion and Why Pros Bet Fractional Kelly (`8.4`)

$$f^* = \frac{bp - q}{b} \quad (\text{discrete}), \qquad f^* = \frac{\mu - r_f}{\sigma^2} \quad (\text{continuous})$$

- **Worked Sizing**: At $55\%$ win rate ($p=0.55, q=0.45$) and even odds ($b=1$), full Kelly bets $f^* = 10\%$ of capital.
- **Why Full Kelly Is Dangerous**: Full Kelly assumes you know true $p$ and $\mu$ without error. Over-betting beyond true $f^*$ *reduces* growth and causes brutal drawdowns. **Half-Kelly ($0.5 f^* = 5\%$)** captures ~75% of maximum theoretical log-growth with roughly one-quarter the variance! Per `[MF-RFC-0002, Section 5]`, our platform enforces $\le 0.5 f^*$.
- **`qtmath` Functions**: `kelly_bet_fraction` (`kelly_fraction`), `kelly_continuous`.

### 4.4. Value at Risk (VaR), Expected Shortfall (ES), and Max Drawdown (`8.5`)

$$\mathrm{VaR}_{95} = 1.645\,\sigma V, \qquad \mathrm{ES}_{95} = \frac{\sigma\,\varphi(1.645)}{0.05}\,V$$

- **Why VaR Alone Is Not Enough**: On a \$1,000,000 portfolio with $2\%$ daily vol, normal 95% VaR is **\$32,897** ("on 95% of days we lose less than \$32.9k")—but VaR says *nothing* about how bad the worst 5% of days get! Expected Shortfall (`ES`) averages losses inside that worst 5% tail (**\$41,254** under normality, and higher empirically on historical fat tails). Max Drawdown measures peak-to-trough equity pain over time (e.g., equity path `100 -> 120 -> 80` suffers a $40/120 = 33.3\%$ max drawdown).
- **`qtmath` Functions**: `parametric_var`, `parametric_es`, `max_drawdown`.

---

## 5. Principal Self-Check Intuition Anchor

1. **Alpha Audit**: Always ask `risk-sentinel`: *"After regressing out `MKT`, `SMB`, and `HML`, how much annualized net $\alpha$ remains?"*
2. **Half-Kelly Discipline**: Never run full Kelly on estimated market edges.
3. **ES + MaxDD Over VaR**: Judge worst-case pain by Expected Shortfall (fat-tail stress) and Max Drawdown, never VaR alone.

---

## 6. Security and Capital Risk Considerations

1. **Correlation Breakdown in Crises**: Assets with calm-regime correlation $\rho = 0.2$ routinely spike toward $\rho \to 0.8\text{--}0.95$ during liquidity panics, causing realized portfolio volatility to exceed calm-sample `portfolio_volatility`. Gate 2 audits MUST stress-test covariance matrices under crisis correlations.
2. **Leverage Hidden Inside Continuous Kelly**: When $\sigma$ is temporarily compressed in quiet markets, $f^* = (\mu - r_f)/\sigma^2$ can prescribe extreme leverage right before a volatility spike. Continuous Kelly MUST always be paired with hard gross-leverage caps and GARCH volatility floors `[MF-RFC-0102]`.

---

## 7. References

### 7.1. Normative References

- **`[RFC2119]`** Bradner, S., "Key words for use in RFCs to Indicate Requirement Levels", BCP 14, RFC 2119, March 1997.
- **`[RFC8174]`** Leiba, B., "Ambiguity of Uppercase vs Lowercase in RFC 2119 Key Words", BCP 14, RFC 8174, May 2017.
- **`[MF-RFC-0002]`** CIO Orchestrator, "Micro-Fund Charter, Dual Mandate, and Capital Promotion Gates", [../governance/rfc-0002-micro-fund-charter-and-gates.md](../governance/rfc-0002-micro-fund-charter-and-gates.md), December 2026.
- **`[QTMATH]`** 51bodila, "quant-trading-math (`level03_linear_algebra`, `level04_calculus_optimization`, `level08_portfolio_risk`)", GitHub Repository, https://github.com/51bodila/quant-trading-math.

### 7.2. Informative References

- **`[MF-RFC-0100]`** Quant Educator, "Quantitative Trading Curriculum and the Discretionary-to-Quant Bridge", [./rfc-0100-curriculum-and-discretionary-bridge.md](./rfc-0100-curriculum-and-discretionary-bridge.md), December 2026.
- **`[MF-RFC-0102]`** Alpha Researcher, "Time Series Memory, Volatility Clustering, and Stochastic Paths", [./rfc-0102-time-series-and-stochastic-paths.md](./rfc-0102-time-series-and-stochastic-paths.md), December 2026.

---

## 8. Author's Address

**Chief Risk & Validation Officer (`risk-sentinel`)**  
SOUL Specification: [`souls/risk-sentinel.md`](../../souls/risk-sentinel.md)
